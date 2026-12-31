"""TV2 session handlers implementing /api/v1/sessions* from contracts/v1.json."""
from datetime import datetime, timezone
import json
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from .attempts import (
    DEADLINE_SECONDS,
    ApiError,
    _check_idempotency,
    _finalize_attempt,
    _load_puzzle_full,
    _maybe_timeout_attempt,
    _parse_iso,
    _public_attempt,
    _require_profile,
    _save_idempotency,
    public_puzzle,
)
from .storage import transaction, utc_now

router = APIRouter()


class CreateSession(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["practice", "assessment_pre", "assessment_post"]


def _public_session(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "mode": row["mode"],
        "status": row["status"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
    }


def _public_recommendation(row: dict[str, Any]) -> dict[str, Any]:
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


def _get_session_and_check_owner(db, session_id: str, user_id: str) -> dict[str, Any]:
    row = db.execute("SELECT * FROM training_sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy phiên luyện tập.")
    if row["user_id"] != user_id:
        raise ApiError(403, "FORBIDDEN", "Phiên luyện tập không thuộc hồ sơ đang chọn.")
    return dict(row)


def session_summary(db, session_id: str) -> dict[str, Any]:
    rows = db.execute(
        """SELECT status, hint_count, label FROM attempts
           WHERE session_id = ? AND status != 'active'""",
        (session_id,),
    ).fetchall()
    counts = {
        "solved_no_hint": 0,
        "solved_with_hint": 0,
        "failed": 0,
        "abandoned": 0,
        "timeout": 0,
    }
    total_hints = 0
    for row in rows:
        status = row["status"]
        if status in counts:
            counts[status] += 1
        total_hints += int(row["hint_count"])
    total = len(rows)
    return {
        "total_attempts": total,
        **counts,
        "total_hints": total_hints,
        "no_hint_rate": round(counts["solved_no_hint"] / total, 4) if total > 0 else None,
    }


def _build_active_bundle(db, sess: dict[str, Any], user_id: str) -> dict[str, Any] | None:
    att_row = db.execute(
        "SELECT * FROM attempts WHERE session_id = ? AND status = 'active' ORDER BY started_at DESC LIMIT 1",
        (sess["id"],),
    ).fetchone()
    if not att_row:
        return None
    updated, timed_out, _ = _maybe_timeout_attempt(db, dict(att_row), user_id, sess["mode"])
    if timed_out or updated["status"] != "active":
        return None
    rec_row = db.execute(
        "SELECT * FROM recommendations WHERE id = ?",
        (updated["recommendation_id"],),
    ).fetchone()
    puzzle = _load_puzzle_full(db, updated["puzzle_id"])
    elapsed_ms = int((datetime.now(timezone.utc) - _parse_iso(updated["started_at"])).total_seconds() * 1000)
    remaining = max(0, DEADLINE_SECONDS - elapsed_ms // 1000)
    attempt_pub = _public_attempt(dict(updated))
    attempt_pub["remaining_seconds"] = remaining
    if updated["hint_count"]:
        hint_row = db.execute(
            "SELECT content FROM hint_events WHERE attempt_id = ? ORDER BY level ASC LIMIT 1",
            (updated["id"],),
        ).fetchone()
        if hint_row:
            attempt_pub["hint_content"] = hint_row["content"]
    return {
        "attempt": attempt_pub,
        "puzzle": public_puzzle(puzzle, reveal_themes=False),
        "recommendation": _public_recommendation(dict(rec_row)) if rec_row else None,
        "remaining_seconds": remaining,
    }


@router.post("/api/v1/sessions", status_code=201)
def create_session(
    body: CreateSession,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = "/api/v1/sessions"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        if body.mode in ("assessment_pre", "assessment_post"):
            pre_form = user.get("pretest_form") or "A"
            form_code = pre_form if body.mode == "assessment_pre" else ("B" if pre_form == "A" else "A")
            count = db.execute(
                "SELECT COUNT(*) FROM assessment_sets WHERE form_code = ?",
                (form_code,),
            ).fetchone()[0]
            if count < 12:
                raise ApiError(
                    409,
                    "CATALOG_EXHAUSTED",
                    f"Bộ đề kiểm tra {form_code} chưa đủ 12 câu hợp lệ (hiện có {count}/12).",
                )

        session_id = str(uuid4())
        now_iso = utc_now()
        row = db.execute(
            """INSERT INTO training_sessions (id, user_id, mode, status, started_at, ended_at)
               VALUES (?, ?, ?, 'active', ?, NULL) RETURNING *""",
            (session_id, user["id"], body.mode, now_iso),
        ).fetchone()
        result = _public_session(dict(row))
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 201, result)
        return result


@router.get("/api/v1/sessions/{session_id}")
def get_session(session_id: str, user: dict[str, Any] = Depends(_require_profile)):
    with transaction(write=True) as db:
        sess = _get_session_and_check_owner(db, session_id, user["id"])
        active_bundle = _build_active_bundle(db, sess, user["id"])
        summary = session_summary(db, session_id)
        sess_pub = _public_session(sess)
        return {
            **sess_pub,
            "session": sess_pub,
            "active_attempt": active_bundle,
            "completed_count": summary["total_attempts"],
            "session_summary": summary,
        }


@router.post("/api/v1/sessions/{session_id}/end")
def end_session(
    session_id: str,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/sessions/{session_id}/end"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, {})
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        sess = _get_session_and_check_owner(db, session_id, user["id"])
        now_iso = utc_now()
        active_row = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active'",
            (session_id,),
        ).fetchall()
        for row in active_row:
            updated, timed_out, _ = _maybe_timeout_attempt(db, dict(row), user["id"], sess["mode"])
            if not timed_out and updated["status"] == "active":
                _finalize_attempt(db, updated, user["id"], sess["mode"], "abandoned", now_iso, inc_revision=True)
                db.execute(
                    """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
                       VALUES (?, ?, 'finish', NULL, ?, ?)""",
                    (str(uuid4()), updated["id"], now_iso, json.dumps({"reason": "session_end"})),
                )

        if sess["status"] == "active":
            sess_row = db.execute(
                "UPDATE training_sessions SET status = 'completed', ended_at = ? WHERE id = ? RETURNING *",
                (now_iso, session_id),
            ).fetchone()
            sess_pub = _public_session(dict(sess_row))
        else:
            sess_pub = _public_session(sess)

        result = {
            **sess_pub,
            "session_summary": session_summary(db, session_id),
        }
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 200, result)
        return result
