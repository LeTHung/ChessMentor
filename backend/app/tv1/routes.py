"""FastAPI routes for TV1: Learner profiles, consent, A/B assessments, and progress.

Aligned with ``contracts/v1.json`` (base path ``/api/v1``), canonical 17-table
``backend/app/db/schema.sql``, TV2's ``backend/app/sessions.py``, and
``backend/app/attempts.py``.

Routers (clean 4-way split, zero overlap with TV2/TV3):
- ``tv1_learners_router`` (also exported as ``router`` and ``tv1_core_router``):
  owns strictly the 6 ``/learners*`` routes (including ``/learners/{id}/profile``
  and ``/learners/{id}/progress``). Has ZERO path+method overlap with TV2's
  ``sessions.router`` / ``attempts.router`` and TV3's ``ml_routes.router``.
- ``standalone_assessment_rec_router``: owns assessment ``POST /sessions/{id}/recommendations``
  for standalone TV1 mode/tests when TV3's ``ml_routes.router`` is not mounted.
- ``standalone_sessions_router``: owns ``/sessions`` and ``/sessions/{id}*``
  for standalone TV1 mode/tests when TV2's ``sessions.router`` is not mounted.
- ``standalone_attempt_router``: owns ``/attempts/*`` for standalone TV1 mode/tests
  when TV2's ``attempts.router`` is not mounted.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import secrets
import sqlite3
import statistics
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .chess_rules import UCI_RE, validate_and_apply_uci
from .db import (
    THEMES,
    initial_theme_stats,
    parse_utc,
    sha256_hex,
    transaction,
    utc_now,
)

DEADLINE_MS = 300_000
ASSESSMENT_TOTAL = 12
POLICY_ASSESSMENT = "assessment-v1"
FEATURE_SCHEMA_VERSION = "features-v1"

THEME_LABELS_VI = {
    "fork": "Đòn đôi (Fork)",
    "pin": "Ghim quân (Pin)",
    "mate": "Chiếu hết (Mate)",
}

# Balanced 2x2 block rotation for (experiment_group, pretest_form)
BLOCK_2X2: tuple[tuple[str, str], ...] = (
    ("personalized", "A"),
    ("fixed", "B"),
    ("personalized", "B"),
    ("fixed", "A"),
)

tv1_learners_router = APIRouter(prefix="/api/v1", tags=["tv1-learners-progress"])
standalone_assessment_rec_router = APIRouter(
    prefix="/api/v1", tags=["tv1-standalone-assessment-rec"]
)
standalone_sessions_router = APIRouter(prefix="/api/v1", tags=["tv1-standalone-sessions"])
standalone_attempt_router = APIRouter(prefix="/api/v1", tags=["tv1-standalone-attempts"])

# Backward-compatible aliases for host integration
tv1_core_router = tv1_learners_router
router = tv1_learners_router


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def error_response(exc: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "request_id": str(uuid4()),
                "details": exc.details,
            }
        },
    )


# ==================== Pydantic Request Models ====================


class CreateLearnerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str
    consent: bool

    @field_validator("display_name")
    @classmethod
    def check_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not (1 <= len(trimmed) <= 40):
            raise ValueError("Tên hiển thị phải dài từ 1 đến 40 ký tự.")
        return trimmed


class CreateSessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["practice", "assessment_pre", "assessment_post"]


class MoveSubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    uci: str
    revision: int = Field(ge=0, strict=True)

    @field_validator("uci")
    @classmethod
    def check_uci(cls, v: str) -> str:
        if not UCI_RE.match(v):
            raise ValueError("Nước đi UCI không đúng định dạng.")
        return v


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: int = Field(ge=1, le=3, strict=True)
    revision: int = Field(ge=0, strict=True)


class FinishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["abandoned"]
    revision: int = Field(ge=0, strict=True)


class ClientEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    event_type: Literal["focus", "blur"]
    client_at: str | None = None

    @field_validator("client_at")
    @classmethod
    def check_client_at(cls, v: str | None) -> str | None:
        if v is not None:
            parse_utc(v)
        return v


# ==================== Helpers ====================


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ApiError(401, "UNAUTHORIZED", "Thiếu mã xác thực Bearer.")
    token = authorization[7:].strip()
    if not token:
        raise ApiError(401, "UNAUTHORIZED", "Mã xác thực không hợp lệ.")
    return token


def _extract_device_token(
    authorization: str | None, x_device_token: str | None
) -> str:
    if x_device_token and x_device_token.strip():
        return x_device_token.strip()
    return _extract_bearer(authorization)


def _extract_profile_token(
    authorization: str | None, x_profile_token: str | None
) -> str:
    if x_profile_token and x_profile_token.strip():
        return x_profile_token.strip()
    return _extract_bearer(authorization)


def _auth_device(
    db: sqlite3.Connection,
    authorization: str | None,
    x_device_token: str | None = None,
) -> str:
    token = _extract_device_token(authorization, x_device_token)
    row = db.execute(
        "SELECT id FROM devices WHERE token_hash = ?", (sha256_hex(token),)
    ).fetchone()
    if row is None:
        raise ApiError(401, "UNAUTHORIZED", "Mã thiết bị không hợp lệ.")
    return str(row["id"])


def _auth_profile(
    db: sqlite3.Connection,
    authorization: str | None,
    x_profile_token: str | None = None,
) -> sqlite3.Row:
    token = _extract_profile_token(authorization, x_profile_token)
    row = db.execute(
        "SELECT * FROM users WHERE profile_token_hash = ?", (sha256_hex(token),)
    ).fetchone()
    if row is None:
        raise ApiError(401, "UNAUTHORIZED", "Phiên hồ sơ không hợp lệ. Vui lòng chọn lại hồ sơ.")
    return row


def _require_idempotency_key(key: str | None) -> str:
    if not key:
        raise ApiError(400, "BAD_REQUEST", "Thiếu header Idempotency-Key (UUID).")
    try:
        return str(UUID(key))
    except ValueError as exc:
        raise ApiError(400, "BAD_REQUEST", "Idempotency-Key phải là UUID hợp lệ.") from exc


def _request_hash(payload: dict[str, Any] | None) -> str:
    canonical = json.dumps(payload or {}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256_hex(canonical)


def _lookup_idempotency(
    db: sqlite3.Connection,
    principal: str,
    method: str,
    path: str,
    key: str,
    req_hash: str,
) -> JSONResponse | Response | None:
    row = db.execute(
        """
        SELECT request_hash, response, status_code, expires_at
        FROM idempotency_records
        WHERE principal = ? AND method = ? AND path = ? AND key = ?
        """,
        (principal, method, path, key),
    ).fetchone()
    if row is None:
        return None
    if parse_utc(row["expires_at"]) <= datetime.now(timezone.utc):
        db.execute(
            "DELETE FROM idempotency_records WHERE principal = ? AND method = ? AND path = ? AND key = ?",
            (principal, method, path, key),
        )
        return None
    if row["request_hash"] != req_hash:
        raise ApiError(
            409,
            "KEY_REUSED",
            "Idempotency-Key đã được dùng cho nội dung yêu cầu khác.",
        )
    status = int(row["status_code"])
    if status == 204:
        return Response(status_code=204)
    return JSONResponse(status_code=status, content=json.loads(row["response"]))


def _store_idempotency(
    db: sqlite3.Connection,
    principal: str,
    method: str,
    path: str,
    key: str,
    req_hash: str,
    status_code: int,
    body: dict[str, Any] | None,
) -> None:
    expires_at = (
        (datetime.now(timezone.utc) + timedelta(hours=24))
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )
    db.execute(
        """
        INSERT OR REPLACE INTO idempotency_records(
            principal, method, path, key, request_hash, response, status_code, expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            principal,
            method,
            path,
            key,
            req_hash,
            json.dumps(body if body is not None else {}, ensure_ascii=False),
            status_code,
            expires_at,
        ),
    )


def _serialize_user(row: sqlite3.Row) -> dict[str, Any]:
    """Public User projection (single-blind: omits experiment_group and pretest_form)."""
    return {
        "id": row["id"],
        "display_name": row["display_name"],
        "consent": bool(row["consent"]),
        "created_at": row["created_at"],
    }


def _serialize_profile(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "user_id": row["user_id"],
        "rating": float(row["rating"]),
        "theme_stats": json.loads(row["theme_stats"]),
        "updated_at": row["updated_at"],
    }


def _serialize_session(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "mode": row["mode"],
        "status": row["status"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
    }


def _serialize_attempt(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "recommendation_id": row["recommendation_id"],
        "puzzle_id": row["puzzle_id"],
        "model_version_id": row["model_version_id"],
        "status": row["status"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "duration_ms": int(row["duration_ms"]) if row["duration_ms"] is not None else None,
        "hint_count": int(row["hint_count"]),
        "revision": int(row["revision"]),
        "current_fen": row["current_fen"],
        "next_ply": int(row["next_ply"]),
        "label": int(row["label"]) if row["label"] is not None else None,
        "source": row["source"],
        "consent_at_start": bool(row["consent_at_start"]),
    }


def _serialize_recommendation_public(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "puzzle_id": row["puzzle_id"],
        "model_version_id": row["model_version_id"],
        "policy_version": row["policy_version"],
        "feature_schema_version": row["feature_schema_version"],
        "predicted_probability": float(row["predicted_probability"]),
        "reason": row["reason"],
        "created_at": row["created_at"],
    }


def _get_puzzle_themes(db: sqlite3.Connection, puzzle_id: str) -> list[str]:
    rows = db.execute(
        "SELECT theme FROM puzzle_themes WHERE puzzle_id = ? ORDER BY theme",
        (puzzle_id,),
    ).fetchall()
    return [str(r["theme"]) for r in rows]


def _serialize_puzzle_public(
    db: sqlite3.Connection, puzzle_row: sqlite3.Row, *, hide_themes: bool = True
) -> dict[str, Any]:
    """Public puzzle projection — hides solution_uci, source_url, and active themes."""
    return {
        "id": puzzle_row["id"],
        "dataset_version": puzzle_row["dataset_version"],
        "fen": puzzle_row["fen"],
        "themes": [] if hide_themes else _get_puzzle_themes(db, puzzle_row["id"]),
        "rating": int(puzzle_row["rating"]),
    }


def _form_for_session(user_row: sqlite3.Row, mode: str) -> str | None:
    pre_form = str(user_row["pretest_form"])
    if mode == "assessment_pre":
        return pre_form
    if mode == "assessment_post":
        return "B" if pre_form == "A" else "A"
    return None


def _session_theme_breakdown(
    db: sqlite3.Connection, session_id: str
) -> dict[str, dict[str, int]]:
    """Return per-theme solved/total counts strictly across terminal attempts in session."""
    breakdown = {theme: {"solved": 0, "total": 0} for theme in THEMES}
    rows = db.execute(
        """
        SELECT pt.theme, a.status, a.label
        FROM attempts a
        JOIN puzzle_themes pt ON pt.puzzle_id = a.puzzle_id
        WHERE a.session_id = ? AND a.status != 'active'
        """,
        (session_id,),
    ).fetchall()
    for row in rows:
        theme = str(row["theme"])
        if theme in breakdown:
            breakdown[theme]["total"] += 1
            if row["status"] == "solved_no_hint" and int(row["label"]) == 1:
                breakdown[theme]["solved"] += 1
    return breakdown


def _update_profile_after_terminal(
    db: sqlite3.Connection,
    user_id: str,
    puzzle_id: str,
    puzzle_rating: int,
    label: int,
    now_iso: str,
) -> None:
    profile = db.execute(
        "SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)
    ).fetchone()
    if profile is None:
        return
    r_old = float(profile["rating"])
    expected = 1.0 / (1.0 + 10.0 ** ((float(puzzle_rating) - r_old) / 400.0))
    r_new = r_old + 16.0 * (float(label) - expected)

    stats = json.loads(profile["theme_stats"])
    for theme in _get_puzzle_themes(db, puzzle_id):
        cur = stats.get(theme, {"alpha": 1.0, "beta": 1.0, "count": 0})
        cur["alpha"] = float(cur["alpha"]) + float(label)
        cur["beta"] = float(cur["beta"]) + float(1 - label)
        cur["count"] = int(cur["count"]) + 1
        stats[theme] = cur

    db.execute(
        "UPDATE learner_profiles SET rating = ?, theme_stats = ?, updated_at = ? WHERE user_id = ?",
        (round(r_new, 4), json.dumps(stats), now_iso, user_id),
    )


def _finalize_attempt(
    db: sqlite3.Connection,
    attempt_row: sqlite3.Row,
    user_id: str,
    status: str,
    new_fen: str | None = None,
    new_ply: int | None = None,
) -> sqlite3.Row:
    now_iso = utc_now()
    started = parse_utc(attempt_row["started_at"])
    ended = parse_utc(now_iso)
    duration_ms = max(0, int((ended - started).total_seconds() * 1000))
    if ended < started:
        now_iso = attempt_row["started_at"]
        duration_ms = 0
    label = 1 if status == "solved_no_hint" else 0
    fen_val = new_fen if new_fen is not None else attempt_row["current_fen"]
    ply_val = new_ply if new_ply is not None else int(attempt_row["next_ply"])

    updated = db.execute(
        """
        UPDATE attempts
        SET status = ?, ended_at = ?, duration_ms = ?, label = ?,
            current_fen = ?, next_ply = ?, revision = revision + 1
        WHERE id = ? AND status = 'active'
        RETURNING *
        """,
        (status, now_iso, duration_ms, label, fen_val, ply_val, attempt_row["id"]),
    ).fetchone()
    if updated is None:
        return db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_row["id"],)).fetchone()

    puzzle_row = db.execute(
        "SELECT rating FROM puzzles WHERE id = ?", (attempt_row["puzzle_id"],)
    ).fetchone()
    if puzzle_row is not None:
        _update_profile_after_terminal(
            db, user_id, attempt_row["puzzle_id"], int(puzzle_row["rating"]), label, now_iso
        )
    db.execute(
        """
        INSERT INTO interaction_events(id, attempt_id, event_type, client_at, server_at, payload)
        VALUES (?, ?, 'finish', NULL, ?, ?)
        """,
        (
            str(uuid4()),
            attempt_row["id"],
            now_iso,
            json.dumps({"status": status, "label": label}),
        ),
    )
    return updated


def _enforce_deadline(
    db: sqlite3.Connection, attempt_row: sqlite3.Row, user_id: str
) -> sqlite3.Row:
    if attempt_row["status"] != "active":
        return attempt_row
    elapsed_ms = (datetime.now(timezone.utc) - parse_utc(attempt_row["started_at"])).total_seconds() * 1000
    if elapsed_ms < DEADLINE_MS:
        return attempt_row
    return _finalize_attempt(db, attempt_row, user_id, "timeout")


def _build_feature_snapshot(
    db: sqlite3.Connection,
    user_id: str,
    puzzle_row: sqlite3.Row,
    themes: list[str],
    started_at: str,
) -> dict[str, Any]:
    sol = json.loads(puzzle_row["solution_uci"])
    hist = db.execute(
        """
        SELECT a.label, a.hint_count, a.duration_ms
        FROM attempts a
        JOIN training_sessions s ON s.id = a.session_id
        WHERE s.user_id = ?
          AND s.mode = 'practice'
          AND a.source = 'real'
          AND a.status != 'active'
          AND a.ended_at < ?
        """,
        (user_id, started_at),
    ).fetchall()

    prior_count = len(hist)
    if prior_count > 0:
        successes = sum(int(r["label"]) for r in hist)
        prior_no_hint_rate = (successes + 1.0) / (prior_count + 2.0)
        prior_mean_hints = sum(int(r["hint_count"]) for r in hist) / prior_count
        prior_median_duration_ms = float(statistics.median(int(r["duration_ms"]) for r in hist))
    else:
        prior_no_hint_rate = 0.5
        prior_mean_hints = 0.0
        prior_median_duration_ms = 60000.0

    profile = db.execute(
        "SELECT theme_stats FROM learner_profiles WHERE user_id = ?", (user_id,)
    ).fetchone()
    stats = json.loads(profile["theme_stats"]) if profile else initial_theme_stats()
    means = [
        float(stats[t]["alpha"]) / (float(stats[t]["alpha"]) + float(stats[t]["beta"]))
        for t in themes
        if t in stats
    ]
    theme_mastery = sum(means) / len(means) if means else 0.5

    return {
        "puzzle_rating": float(puzzle_row["rating"]),
        "solution_plies": max(1, len(sol)),
        "theme_fork": 1 if "fork" in themes else 0,
        "theme_pin": 1 if "pin" in themes else 0,
        "theme_mate": 1 if "mate" in themes else 0,
        "prior_count": prior_count,
        "prior_no_hint_rate": round(prior_no_hint_rate, 6),
        "prior_mean_hints": round(prior_mean_hints, 6),
        "prior_median_duration_ms": prior_median_duration_ms,
        "theme_mastery": round(theme_mastery, 6),
    }


def _compute_assessment_score(
    db: sqlite3.Connection, user_id: str, mode: str
) -> float | None:
    """Return solved_no_hint_count / 12 strictly when terminal attempts exist for mode."""
    latest_session = db.execute(
        """
        SELECT s.id
        FROM training_sessions s
        WHERE s.user_id = ? AND s.mode = ?
          AND EXISTS (SELECT 1 FROM attempts a WHERE a.session_id = s.id AND a.status != 'active')
        ORDER BY s.started_at DESC
        LIMIT 1
        """,
        (user_id, mode),
    ).fetchone()
    if latest_session is None:
        return None
    solved = db.execute(
        """
        SELECT COUNT(*) AS c
        FROM attempts
        WHERE session_id = ? AND status = 'solved_no_hint' AND label = 1
        """,
        (latest_session["id"],),
    ).fetchone()
    return round(float(solved["c"]) / float(ASSESSMENT_TOTAL), 4)


# ==================== TV1 Learners & Progress Router (Zero overlap with TV2) ====================


@tv1_learners_router.post("/learners", status_code=201)
def create_learner(
    payload: CreateLearnerRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_device_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump())
    with transaction() as db:
        device_id = _auth_device(db, authorization, x_device_token)
        principal = f"device:{device_id}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        # Balanced 2x2 counterbalancing across (experiment_group, pretest_form)
        cnt_row = db.execute("SELECT COUNT(*) AS c FROM users WHERE id != 'tv2-local-demo'").fetchone()
        experiment_group, pretest_form = BLOCK_2X2[int(cnt_row["c"]) % len(BLOCK_2X2)]

        user_id = str(uuid4())
        profile_token = secrets.token_urlsafe(32)
        now_iso = utc_now()
        stats = initial_theme_stats()

        db.execute(
            """
            INSERT INTO users(
                id, device_id, display_name, consent, experiment_group, pretest_form, profile_token_hash, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                device_id,
                payload.display_name,
                1 if payload.consent else 0,
                experiment_group,
                pretest_form,
                sha256_hex(profile_token),
                now_iso,
            ),
        )
        db.execute(
            """
            INSERT INTO learner_profiles(user_id, rating, theme_stats, updated_at)
            VALUES (?, 1200.0, ?, ?)
            """,
            (user_id, json.dumps(stats), now_iso),
        )
        user_row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        profile_row = db.execute("SELECT * FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()

        body = {
            "user": _serialize_user(user_row),
            "profile": _serialize_profile(profile_row),
            "profile_token": profile_token,
        }
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 201, body)
        return JSONResponse(status_code=201, content=body)


@tv1_learners_router.get("/learners")
def list_learners(
    authorization: str | None = Header(default=None),
    x_device_token: str | None = Header(default=None),
):
    with transaction() as db:
        device_id = _auth_device(db, authorization, x_device_token)
        rows = db.execute(
            "SELECT * FROM users WHERE device_id = ? ORDER BY created_at DESC",
            (device_id,),
        ).fetchall()
        return [_serialize_user(r) for r in rows]


@tv1_learners_router.post("/learners/{learner_id}/select")
def select_learner(
    learner_id: str,
    authorization: str | None = Header(default=None),
    x_device_token: str | None = Header(default=None),
):
    with transaction() as db:
        device_id = _auth_device(db, authorization, x_device_token)
        user_row = db.execute("SELECT * FROM users WHERE id = ?", (learner_id,)).fetchone()
        if user_row is None:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy hồ sơ người học.")
        if user_row["device_id"] != device_id:
            raise ApiError(403, "FORBIDDEN", "Hồ sơ không thuộc thiết bị này.")
        profile_token = secrets.token_urlsafe(32)
        db.execute(
            "UPDATE users SET profile_token_hash = ? WHERE id = ?",
            (sha256_hex(profile_token), learner_id),
        )
        profile_row = db.execute(
            "SELECT * FROM learner_profiles WHERE user_id = ?", (learner_id,)
        ).fetchone()
        return {
            "user": _serialize_user(user_row),
            "profile": _serialize_profile(profile_row),
            "profile_token": profile_token,
        }


@tv1_learners_router.delete("/learners/{learner_id}", status_code=204)
def delete_learner(
    learner_id: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash({})
    with transaction() as db:
        raw_token = _extract_profile_token(authorization, x_profile_token)
        principal = f"token:{sha256_hex(raw_token)}"
        replay = _lookup_idempotency(db, principal, "DELETE", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        user_row = db.execute(
            "SELECT * FROM users WHERE profile_token_hash = ?", (sha256_hex(raw_token),)
        ).fetchone()
        if user_row is None:
            raise ApiError(401, "UNAUTHORIZED", "Phiên hồ sơ không hợp lệ.")
        if user_row["id"] != learner_id:
            raise ApiError(403, "FORBIDDEN", "Chỉ được phép xóa hồ sơ đang chọn.")

        pseudonym_hash = sha256_hex(f"deleted:{learner_id}")
        db.execute(
            "INSERT OR REPLACE INTO deletion_tombstones(pseudonym_hash, deleted_at) VALUES (?, ?)",
            (pseudonym_hash, utc_now()),
        )
        db.execute("DELETE FROM users WHERE id = ?", (learner_id,))
        _store_idempotency(db, principal, "DELETE", request.url.path, key, req_hash, 204, None)
        return Response(status_code=204)


@tv1_learners_router.get("/learners/{learner_id}/profile")
def get_learner_profile(
    learner_id: str,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
):
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        if user_row["id"] != learner_id:
            raise ApiError(403, "FORBIDDEN", "Không có quyền xem hồ sơ này.")
        profile_row = db.execute(
            "SELECT * FROM learner_profiles WHERE user_id = ?", (learner_id,)
        ).fetchone()
        if profile_row is None:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy hồ sơ năng lực.")
        return _serialize_profile(profile_row)


@tv1_learners_router.get("/learners/{learner_id}/progress")
def get_learner_progress(
    learner_id: str,
    from_at: str | None = Query(default=None),
    to_at: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
):
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        if user_row["id"] != learner_id:
            raise ApiError(403, "FORBIDDEN", "Không có quyền xem tiến bộ của hồ sơ này.")

        now_dt = datetime.now(timezone.utc)
        try:
            to_dt = parse_utc(to_at) if to_at else now_dt
            from_dt = parse_utc(from_at) if from_at else (to_dt - timedelta(days=30))
        except ValueError as exc:
            raise ApiError(422, "VALIDATION_ERROR", "Mốc thời gian phải đúng định dạng UTC ISO8601 (Z).") from exc

        if from_dt > to_dt:
            raise ApiError(422, "VALIDATION_ERROR", "Ngày bắt đầu không được lớn hơn ngày kết thúc.")
        if (to_dt - from_dt) > timedelta(days=366):
            raise ApiError(422, "VALIDATION_ERROR", "Khoảng lọc tối đa là 366 ngày.")

        from_iso = from_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        to_iso = to_dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")

        practice_rows = db.execute(
            """
            SELECT a.label, a.duration_ms, a.hint_count
            FROM attempts a
            JOIN training_sessions s ON s.id = a.session_id
            WHERE s.user_id = ?
              AND s.mode = 'practice'
              AND a.source = 'real'
              AND a.status != 'active'
              AND a.ended_at >= ?
              AND a.ended_at <= ?
            """,
            (learner_id, from_iso, to_iso),
        ).fetchall()

        attempt_count = len(practice_rows)
        if attempt_count > 0:
            no_hint_success_rate: float | None = round(
                sum(int(r["label"]) for r in practice_rows) / attempt_count, 4
            )
            median_duration_ms: int | None = int(
                round(statistics.median(int(r["duration_ms"]) for r in practice_rows))
            )
            mean_hints: float | None = round(
                sum(int(r["hint_count"]) for r in practice_rows) / attempt_count, 4
            )
        else:
            no_hint_success_rate = None
            median_duration_ms = None
            mean_hints = None

        profile_row = db.execute(
            "SELECT theme_stats FROM learner_profiles WHERE user_id = ?", (learner_id,)
        ).fetchone()
        theme_stats = json.loads(profile_row["theme_stats"]) if profile_row else initial_theme_stats()

        pretest_score = _compute_assessment_score(db, learner_id, "assessment_pre")
        posttest_score = _compute_assessment_score(db, learner_id, "assessment_post")

        return {
            "user_id": learner_id,
            "from_at": from_iso,
            "to_at": to_iso,
            "attempt_count": attempt_count,
            "no_hint_success_rate": no_hint_success_rate,
            "median_duration_ms": median_duration_ms,
            "mean_hints": mean_hints,
            "theme_stats": theme_stats,
            "pretest_score": pretest_score,
            "posttest_score": posttest_score,
        }


@standalone_assessment_rec_router.post("/sessions/{session_id}/recommendations", status_code=201)
def create_recommendation(
    session_id: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash({})
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        session_row = db.execute(
            "SELECT * FROM training_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session_row is None:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.")
        if session_row["user_id"] != user_row["id"]:
            raise ApiError(403, "FORBIDDEN", "Không có quyền lấy bài trong phiên này.")
        if session_row["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Phiên làm bài đã kết thúc.")

        active_attempt = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchone()
        if active_attempt is not None:
            active_attempt = _enforce_deadline(db, active_attempt, user_row["id"])
            if active_attempt["status"] == "active":
                raise ApiError(409, "ACTIVE_ATTEMPT", "Đang có bài chưa hoàn thành trong phiên.")

        mode = str(session_row["mode"])
        form_code = _form_for_session(user_row, mode)
        if form_code is not None:
            next_puzzle = db.execute(
                """
                SELECT p.*
                FROM assessment_sets a
                JOIN puzzles p ON p.id = a.puzzle_id
                WHERE a.form_code = ?
                  AND p.id NOT IN (SELECT puzzle_id FROM attempts WHERE session_id = ?)
                ORDER BY a.position_order ASC
                LIMIT 1
                """,
                (form_code, session_id),
            ).fetchone()
            policy_version = POLICY_ASSESSMENT
            reason = "assessment"
            predicted_prob = 0.5
        else:
            raise ApiError(
                409,
                "CATALOG_EXHAUSTED",
                "Chức năng giao bài luyện tập thích nghi thuộc phân hệ TV3.",
            )

        if next_puzzle is None:
            raise ApiError(409, "CATALOG_EXHAUSTED", "Đã hoàn thành đủ 12 câu trong bộ đề.")

        themes = _get_puzzle_themes(db, next_puzzle["id"])
        now_iso = utc_now()
        snapshot = _build_feature_snapshot(db, user_row["id"], next_puzzle, themes, now_iso)

        rec_id = str(uuid4())
        attempt_id = str(uuid4())
        db.execute(
            """
            INSERT INTO recommendations(
                id, session_id, puzzle_id, model_version_id, policy_version,
                feature_schema_version, feature_snapshot, predicted_probability, reason, created_at
            ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec_id,
                session_id,
                next_puzzle["id"],
                policy_version,
                FEATURE_SCHEMA_VERSION,
                json.dumps(snapshot),
                predicted_prob,
                reason,
                now_iso,
            ),
        )
        db.execute(
            """
            INSERT INTO attempts(
                id, session_id, recommendation_id, puzzle_id, model_version_id,
                status, started_at, ended_at, duration_ms, hint_count, revision,
                current_fen, next_ply, label, source, consent_at_start
            ) VALUES (?, ?, ?, ?, NULL, 'active', ?, NULL, NULL, 0, 0, ?, 0, NULL, 'real', ?)
            """,
            (
                attempt_id,
                session_id,
                rec_id,
                next_puzzle["id"],
                now_iso,
                next_puzzle["fen"],
                int(user_row["consent"]),
            ),
        )

        rec_row = db.execute("SELECT * FROM recommendations WHERE id = ?", (rec_id,)).fetchone()
        attempt_row = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
        body = {
            "recommendation": _serialize_recommendation_public(rec_row),
            "puzzle": _serialize_puzzle_public(db, next_puzzle, hide_themes=True),
            "attempt": _serialize_attempt(attempt_row),
        }
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 201, body)
        return JSONResponse(status_code=201, content=body)


# ==================== Standalone Sessions Router (mounted only by tv1/app.py) ====================


@standalone_sessions_router.post("/sessions", status_code=201)
def create_session(
    payload: CreateSessionRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump())
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        session_id = str(uuid4())
        now_iso = utc_now()
        db.execute(
            """
            INSERT INTO training_sessions(id, user_id, mode, status, started_at, ended_at)
            VALUES (?, ?, ?, 'active', ?, NULL)
            """,
            (session_id, user_row["id"], payload.mode, now_iso),
        )
        session_row = db.execute("SELECT * FROM training_sessions WHERE id = ?", (session_id,)).fetchone()
        body = _serialize_session(session_row)
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 201, body)
        return JSONResponse(status_code=201, content=body)


@standalone_sessions_router.get("/sessions/{session_id}")
def get_session(
    session_id: str,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
):
    """Returns TV2-compatible session payload with active_attempt bundle."""
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        session_row = db.execute(
            "SELECT * FROM training_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session_row is None:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.")
        if session_row["user_id"] != user_row["id"]:
            raise ApiError(403, "FORBIDDEN", "Không có quyền truy cập phiên này.")

        active_row = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchone()
        active_bundle: dict[str, Any] | None = None
        if active_row is not None:
            active_row = _enforce_deadline(db, active_row, user_row["id"])
            if active_row["status"] == "active":
                p_row = db.execute(
                    "SELECT * FROM puzzles WHERE id = ?", (active_row["puzzle_id"],)
                ).fetchone()
                rec_row = db.execute(
                    "SELECT * FROM recommendations WHERE id = ?",
                    (active_row["recommendation_id"],),
                ).fetchone()
                elapsed_ms = (
                    datetime.now(timezone.utc) - parse_utc(active_row["started_at"])
                ).total_seconds() * 1000
                remaining = max(0, (DEADLINE_MS - int(elapsed_ms)) // 1000)
                if p_row is not None:
                    attempt_pub = _serialize_attempt(active_row)
                    attempt_pub["remaining_seconds"] = remaining
                    active_bundle = {
                        "attempt": attempt_pub,
                        "puzzle": _serialize_puzzle_public(db, p_row, hide_themes=True),
                        "recommendation": _serialize_recommendation_public(rec_row) if rec_row else None,
                        "remaining_seconds": remaining,
                    }

        completed_row = db.execute(
            "SELECT COUNT(*) AS c FROM attempts WHERE session_id = ? AND status != 'active'",
            (session_id,),
        ).fetchone()
        form_code = _form_for_session(user_row, session_row["mode"])
        sess_pub = _serialize_session(session_row)

        return {
            **sess_pub,
            "session": sess_pub,
            "active_attempt": active_bundle,
            "completed_count": int(completed_row["c"]),
            "total_count": ASSESSMENT_TOTAL if form_code else None,
            "form_code": form_code,
            "theme_breakdown": _session_theme_breakdown(db, session_id) if form_code else None,
        }


@standalone_sessions_router.post("/sessions/{session_id}/end")
def end_session(
    session_id: str,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash({})
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        session_row = db.execute(
            "SELECT * FROM training_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if session_row is None:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.")
        if session_row["user_id"] != user_row["id"]:
            raise ApiError(403, "FORBIDDEN", "Không có quyền kết thúc phiên này.")

        active_row = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchone()
        if active_row is not None:
            _finalize_attempt(db, active_row, user_row["id"], "abandoned")

        if session_row["status"] != "completed":
            now_iso = utc_now()
            db.execute(
                "UPDATE training_sessions SET status = 'completed', ended_at = ? WHERE id = ?",
                (now_iso, session_id),
            )
            session_row = db.execute(
                "SELECT * FROM training_sessions WHERE id = ?", (session_id,)
            ).fetchone()

        body = _serialize_session(session_row)
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
        return JSONResponse(status_code=200, content=body)


# ==================== Standalone Attempt Routes (mounted only by tv1/app.py) ====================


def _get_owned_attempt(
    db: sqlite3.Connection, attempt_id: str, user_id: str
) -> tuple[sqlite3.Row, sqlite3.Row]:
    row = db.execute(
        """
        SELECT a.*, s.mode AS session_mode, s.user_id AS owner_id
        FROM attempts a
        JOIN training_sessions s ON s.id = a.session_id
        WHERE a.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy lượt làm bài.")
    if row["owner_id"] != user_id:
        raise ApiError(403, "FORBIDDEN", "Không có quyền truy cập lượt làm bài này.")
    session_row = db.execute(
        "SELECT * FROM training_sessions WHERE id = ?", (row["session_id"],)
    ).fetchone()
    return row, session_row


@standalone_attempt_router.get("/attempts/{attempt_id}")
def get_attempt(
    attempt_id: str,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
):
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        attempt_row, _ = _get_owned_attempt(db, attempt_id, user_row["id"])
        attempt_row = _enforce_deadline(db, attempt_row, user_row["id"])
        body = _serialize_attempt(attempt_row)
        if attempt_row["status"] != "active":
            body["terminal_themes"] = _get_puzzle_themes(db, attempt_row["puzzle_id"])
        return body


@standalone_attempt_router.post("/attempts/{attempt_id}/moves")
def submit_move(
    attempt_id: str,
    payload: MoveSubmissionRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump())
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        attempt_row, _ = _get_owned_attempt(db, attempt_id, user_row["id"])
        attempt_row = _enforce_deadline(db, attempt_row, user_row["id"])
        if attempt_row["status"] == "timeout":
            body = {
                "attempt": _serialize_attempt(attempt_row),
                "accepted": False,
                "opponent_uci": None,
                "last_san": None,
                "terminal_themes": _get_puzzle_themes(db, attempt_row["puzzle_id"]),
            }
            _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
            return JSONResponse(status_code=200, content=body)

        if attempt_row["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(attempt_row["revision"]) != payload.revision:
            raise ApiError(
                409,
                "REVISION_CONFLICT",
                "Trạng thái bàn cờ đã thay đổi. Vui lòng tải lại.",
                {"expected_revision": int(attempt_row["revision"])},
            )

        current_fen = str(attempt_row["current_fen"])
        try:
            after_player_fen, last_san = validate_and_apply_uci(current_fen, payload.uci)
        except ValueError as exc:
            raise ApiError(
                422, "ILLEGAL_MOVE", "Nước đi không hợp lệ theo luật cờ vua."
            ) from exc

        puzzle_row = db.execute(
            "SELECT solution_uci FROM puzzles WHERE id = ?", (attempt_row["puzzle_id"],)
        ).fetchone()
        solution_uci: list[str] = json.loads(puzzle_row["solution_uci"])
        ply = int(attempt_row["next_ply"])
        now_iso = utc_now()

        if payload.uci != solution_uci[ply]:
            db.execute(
                """
                INSERT INTO move_submissions(
                    id, attempt_id, uci, revision, accepted, opponent_uci, last_san, server_at
                ) VALUES (?, ?, ?, ?, 0, NULL, ?, ?)
                """,
                (str(uuid4()), attempt_id, payload.uci, payload.revision, last_san, now_iso),
            )
            db.execute(
                """
                INSERT INTO interaction_events(id, attempt_id, event_type, client_at, server_at, payload)
                VALUES (?, ?, 'move', NULL, ?, ?)
                """,
                (
                    str(uuid4()),
                    attempt_id,
                    now_iso,
                    json.dumps({"uci": payload.uci, "accepted": False}),
                ),
            )
            updated = _finalize_attempt(db, attempt_row, user_row["id"], "failed")
            body = {
                "attempt": _serialize_attempt(updated),
                "accepted": False,
                "opponent_uci": None,
                "last_san": last_san,
                "terminal_themes": _get_puzzle_themes(db, attempt_row["puzzle_id"]),
            }
            _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
            return JSONResponse(status_code=200, content=body)

        ply += 1
        next_fen = after_player_fen
        opponent_uci: str | None = None
        if ply < len(solution_uci):
            opponent_uci = solution_uci[ply]
            next_fen, _ = validate_and_apply_uci(after_player_fen, opponent_uci)
            ply += 1

        db.execute(
            """
            INSERT INTO move_submissions(
                id, attempt_id, uci, revision, accepted, opponent_uci, last_san, server_at
            ) VALUES (?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (str(uuid4()), attempt_id, payload.uci, payload.revision, opponent_uci, last_san, now_iso),
        )
        db.execute(
            """
            INSERT INTO interaction_events(id, attempt_id, event_type, client_at, server_at, payload)
            VALUES (?, ?, 'move', NULL, ?, ?)
            """,
            (
                str(uuid4()),
                attempt_id,
                now_iso,
                json.dumps({"uci": payload.uci, "accepted": True, "opponent_uci": opponent_uci}),
            ),
        )

        if ply >= len(solution_uci):
            final_status = (
                "solved_no_hint" if int(attempt_row["hint_count"]) == 0 else "solved_with_hint"
            )
            updated = _finalize_attempt(
                db, attempt_row, user_row["id"], final_status, new_fen=next_fen, new_ply=ply
            )
        else:
            updated = db.execute(
                """
                UPDATE attempts
                SET current_fen = ?, next_ply = ?, revision = revision + 1
                WHERE id = ? AND status = 'active'
                RETURNING *
                """,
                (next_fen, ply, attempt_id),
            ).fetchone()

        body: dict[str, Any] = {
            "attempt": _serialize_attempt(updated),
            "accepted": True,
            "opponent_uci": opponent_uci,
            "last_san": last_san,
        }
        if updated["status"] != "active":
            body["terminal_themes"] = _get_puzzle_themes(db, attempt_row["puzzle_id"])
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
        return JSONResponse(status_code=200, content=body)


@standalone_attempt_router.post("/attempts/{attempt_id}/hints")
def request_hint(
    attempt_id: str,
    payload: HintRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump())
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        attempt_row, session_row = _get_owned_attempt(db, attempt_id, user_row["id"])
        attempt_row = _enforce_deadline(db, attempt_row, user_row["id"])
        if session_row["mode"] in ("assessment_pre", "assessment_post"):
            raise ApiError(
                409,
                "HINT_NOT_ALLOWED",
                "Không được phép sử dụng gợi ý trong bài kiểm tra đánh giá.",
            )
        if attempt_row["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(attempt_row["revision"]) != payload.revision:
            raise ApiError(
                409,
                "REVISION_CONFLICT",
                "Trạng thái bàn cờ đã thay đổi. Vui lòng tải lại.",
                {"expected_revision": int(attempt_row["revision"])},
            )
        if payload.level != 1:
            raise ApiError(422, "VALIDATION_ERROR", "Phiên bản MVP chỉ hỗ trợ gợi ý mức 1 (chủ đề).")
        if int(attempt_row["hint_count"]) >= 1:
            raise ApiError(409, "HINT_ALREADY_USED", "Bạn đã dùng gợi ý cho lượt này.")

        now_iso = utc_now()
        hint_id = str(uuid4())
        themes = _get_puzzle_themes(db, attempt_row["puzzle_id"])
        content = "Chủ đề gợi ý: " + ", ".join(THEME_LABELS_VI.get(t, t) for t in themes)
        db.execute(
            "INSERT INTO hint_events(id, attempt_id, level, content, created_at) VALUES (?, ?, 1, ?, ?)",
            (hint_id, attempt_id, content, now_iso),
        )
        db.execute(
            """
            INSERT INTO interaction_events(id, attempt_id, event_type, client_at, server_at, payload)
            VALUES (?, ?, 'hint', NULL, ?, ?)
            """,
            (str(uuid4()), attempt_id, now_iso, json.dumps({"level": 1})),
        )
        updated = db.execute(
            "UPDATE attempts SET hint_count = hint_count + 1, revision = revision + 1 WHERE id = ? RETURNING *",
            (attempt_id,),
        ).fetchone()
        body = {
            "hint_event": {"id": hint_id, "attempt_id": attempt_id, "level": 1, "created_at": now_iso},
            "content": content,
            "attempt": _serialize_attempt(updated),
        }
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
        return JSONResponse(status_code=200, content=body)


@standalone_attempt_router.post("/attempts/{attempt_id}/finish")
def finish_attempt(
    attempt_id: str,
    payload: FinishRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump())
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        attempt_row, _ = _get_owned_attempt(db, attempt_id, user_row["id"])
        attempt_row = _enforce_deadline(db, attempt_row, user_row["id"])
        if attempt_row["status"] == "timeout":
            body = _serialize_attempt(attempt_row)
            body["terminal_themes"] = _get_puzzle_themes(db, attempt_row["puzzle_id"])
            _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
            return JSONResponse(status_code=200, content=body)
        if attempt_row["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(attempt_row["revision"]) != payload.revision:
            raise ApiError(
                409,
                "REVISION_CONFLICT",
                "Trạng thái bàn cờ đã thay đổi. Vui lòng tải lại.",
                {"expected_revision": int(attempt_row["revision"])},
            )

        updated = _finalize_attempt(db, attempt_row, user_row["id"], "abandoned")
        body = _serialize_attempt(updated)
        body["terminal_themes"] = _get_puzzle_themes(db, attempt_row["puzzle_id"])
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 200, body)
        return JSONResponse(status_code=200, content=body)


@standalone_attempt_router.post("/attempts/{attempt_id}/events", status_code=201)
def record_client_event(
    attempt_id: str,
    payload: ClientEventRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    key = _require_idempotency_key(idempotency_key)
    req_hash = _request_hash(payload.model_dump(mode="json"))
    with transaction() as db:
        user_row = _auth_profile(db, authorization, x_profile_token)
        principal = f"user:{user_row['id']}"
        replay = _lookup_idempotency(db, principal, "POST", request.url.path, key, req_hash)
        if replay is not None:
            return replay

        _get_owned_attempt(db, attempt_id, user_row["id"])
        event_id = str(payload.id)
        existing = db.execute(
            "SELECT * FROM interaction_events WHERE id = ?", (event_id,)
        ).fetchone()
        if existing is not None:
            body = {
                "id": existing["id"],
                "attempt_id": existing["attempt_id"],
                "event_type": existing["event_type"],
                "client_at": existing["client_at"],
                "server_at": existing["server_at"],
                "payload": json.loads(existing["payload"]),
            }
            _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 201, body)
            return JSONResponse(status_code=201, content=body)

        now_iso = utc_now()
        db.execute(
            """
            INSERT INTO interaction_events(id, attempt_id, event_type, client_at, server_at, payload)
            VALUES (?, ?, ?, ?, ?, '{}')
            """,
            (event_id, attempt_id, payload.event_type, payload.client_at, now_iso),
        )
        body = {
            "id": event_id,
            "attempt_id": attempt_id,
            "event_type": payload.event_type,
            "client_at": payload.client_at,
            "server_at": now_iso,
            "payload": {},
        }
        _store_idempotency(db, principal, "POST", request.url.path, key, req_hash, 201, body)
        return JSONResponse(status_code=201, content=body)
