"""TV2 attempt handlers. Session and recommendation creation belong to the host."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any, Callable, Literal
from uuid import uuid4, UUID

import chess
from fastapi import APIRouter, Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .storage import transaction, utc_now, hash_token

router = APIRouter()
DEADLINE_SECONDS = 300
AttemptFinalizer = Callable[[Any, dict[str, Any], str, str, int], dict[str, Any] | None]
_attempt_finalizer: AttemptFinalizer | None = None


def set_attempt_finalizer(fn: AttemptFinalizer | None) -> None:
    """Allow host apps (TV1/TV3) to update learner profile atomically inside _finalize_attempt."""
    global _attempt_finalizer
    _attempt_finalizer = fn
THEME_LABELS_VI = {
    "fork": "Đòn đôi (Fork)",
    "pin": "Ghim quân (Pin)",
    "mate": "Chiếu hết (Mate)",
}
THEME_HINTS_VI = {
    "fork": "Hãy tìm nước đi khiến một quân của bạn đồng thời tấn công hai mục tiêu giá trị của đối phương (thường là Vua và một quân lớn).",
    "pin": "Hãy quan sát các đường thẳng/đường chéo: tìm quân đối phương không thể rời vị trí vì sẽ để lộ Vua hoặc quân giá trị cao hơn phía sau.",
    "mate": "Hãy ưu tiên kiểm tra các nước chiếu cưỡng bức, thu hẹp ô thoát của Vua đối phương để tạo thế chiếu hết.",
}


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


async def api_error_handler(_request: Request, exc: ApiError):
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


async def validation_error_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Dữ liệu yêu cầu không hợp lệ.",
                "request_id": str(uuid4()),
                "details": {"errors": exc.errors()},
            }
        },
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return authorization.strip()



def _require_profile(
    authorization: str | None = Header(default=None),
    x_profile_token: str | None = Header(default=None),
) -> dict[str, Any]:
    token = x_profile_token or _extract_bearer(authorization)
    if not token:
        raise ApiError(401, "UNAUTHORIZED", "Thiếu mã truy cập hồ sơ (profile token).")
    t_hash = hash_token(token)
    with transaction(write=False) as db:
        row = db.execute("SELECT * FROM users WHERE profile_token_hash = ?", (t_hash,)).fetchone()
    if not row:
        raise ApiError(401, "UNAUTHORIZED", "Mã truy cập hồ sơ không hợp lệ hoặc đã bị thu hồi.")
    return dict(row)



def _request_hash(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _check_idempotency(db, principal: str, method: str, path: str, key: str | None, payload: Any):
    if not key or len(key) > 128:
        raise ApiError(400, "BAD_REQUEST", "Thiếu tiêu đề Idempotency-Key.")
    rhash = _request_hash(payload)
    row = db.execute(
        """SELECT * FROM idempotency_records
           WHERE principal=? AND method=? AND path=? AND key=?""",
        (principal, method, path, key),
    ).fetchone()
    if row is None:
        return rhash, None
    if row["request_hash"] != rhash:
        raise ApiError(409, "KEY_REUSED", "Idempotency-Key đã được dùng với nội dung yêu cầu khác.")
    return rhash, (int(row["status_code"]), json.loads(row["response"]))


def _save_idempotency(db, principal: str, method: str, path: str, key: str, rhash: str, status_code: int, response_obj: Any):
    expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat().replace("+00:00", "Z")
    db.execute(
        """INSERT OR REPLACE INTO idempotency_records
           (principal, method, path, key, request_hash, response, status_code, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (principal, method, path, key, rhash, json.dumps(response_obj, ensure_ascii=False), status_code, expires),
    )


def _load_puzzle_themes(db, puzzle_id: str) -> list[str]:
    rows = db.execute("SELECT theme FROM puzzle_themes WHERE puzzle_id = ? ORDER BY theme", (puzzle_id,)).fetchall()
    return [r["theme"] for r in rows]


def _load_puzzle_full(db, puzzle_id: str) -> dict[str, Any]:
    row = db.execute("SELECT * FROM puzzles WHERE id = ?", (puzzle_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy bài tập.")
    return {
        "id": row["id"],
        "dataset_version": row["dataset_version"],
        "fen": row["fen"],
        "solution_uci": json.loads(row["solution_uci"]),
        "rating": int(row["rating"]),
        "position_group": row["position_group"],
        "themes": _load_puzzle_themes(db, row["id"]),
        "source_url": row["source_url"],
    }



def public_puzzle(puzzle: dict[str, Any], reveal_themes: bool = False) -> dict[str, Any]:
    """Strip server-only fields (solution_uci, source_url) and hide themes while attempt is active."""
    return {
        "id": puzzle["id"],
        "dataset_version": puzzle["dataset_version"],
        "fen": puzzle["fen"],
        "themes": list(puzzle["themes"]) if reveal_themes else [],
        "rating": int(puzzle["rating"]),
    }


def _choose_weakest_theme(db, user_id: str, themes: list[str]) -> str:
    if len(themes) <= 1:
        return themes[0]
    row = db.execute("SELECT theme_stats FROM learner_profiles WHERE user_id = ?", (user_id,)).fetchone()
    if not row:
        return sorted(themes)[0]
    try:
        stats = json.loads(row["theme_stats"])
    except (TypeError, ValueError):
        return sorted(themes)[0]

    def mastery(theme: str) -> tuple[float, str]:
        entry = stats.get(theme) or {}
        alpha = float(entry.get("alpha", 1.0))
        beta = float(entry.get("beta", 1.0))
        total = alpha + beta
        return ((alpha / total) if total > 0 else 0.5, theme)

    return min(themes, key=mastery)


def _public_attempt(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "recommendation_id": row["recommendation_id"],
        "puzzle_id": row["puzzle_id"],
        "model_version_id": row["model_version_id"],
        "status": row["status"],
        "started_at": row["started_at"],
        "ended_at": row["ended_at"],
        "duration_ms": row["duration_ms"],
        "hint_count": int(row["hint_count"]),
        "revision": int(row["revision"]),
        "current_fen": row["current_fen"],
        "next_ply": int(row["next_ply"]),
        "label": row["label"],
        "source": row["source"],
        "consent_at_start": bool(row["consent_at_start"]),
    }



def _finalize_attempt(db, attempt_row, user_id: str, mode: str, status: str, now_ts: str, current_fen: str | None = None, next_ply: int | None = None, inc_revision: bool = True):
    started = _parse_iso(attempt_row["started_at"])
    ended = _parse_iso(now_ts)
    if ended < started:
        ended = started
        now_ts = attempt_row["started_at"]
    duration_ms = max(0, int((ended - started).total_seconds() * 1000))
    # Enforce deadline rule: solved_no_hint impossible past 300s
    if duration_ms >= DEADLINE_SECONDS * 1000:
        status = "timeout"
        duration_ms = DEADLINE_SECONDS * 1000
        now_ts = (started + timedelta(seconds=DEADLINE_SECONDS)).isoformat().replace("+00:00", "Z")
    label = 1 if status == "solved_no_hint" else 0
    rev_expr = "revision + 1" if inc_revision else "revision"
    updated = db.execute(
        f"""UPDATE attempts
            SET status = ?, ended_at = ?, duration_ms = ?, label = ?,
                current_fen = COALESCE(?, current_fen),
                next_ply = COALESCE(?, next_ply),
                revision = {rev_expr}
            WHERE id = ? RETURNING *""",
        (status, now_ts, duration_ms, label, current_fen, next_ply, attempt_row["id"]),
    ).fetchone()
    profile_delta = None
    if _attempt_finalizer is not None:
        profile_delta = _attempt_finalizer(db, dict(updated), user_id, mode, label)
    return updated, profile_delta


def _maybe_timeout_attempt(db, attempt_row, user_id: str, mode: str):
    if attempt_row is None or attempt_row["status"] != "active":
        return attempt_row, False, None
    now_dt = datetime.now(timezone.utc)
    started_dt = _parse_iso(attempt_row["started_at"])
    elapsed = (now_dt - started_dt).total_seconds()
    if elapsed >= DEADLINE_SECONDS:
        deadline_iso = (started_dt + timedelta(seconds=DEADLINE_SECONDS)).isoformat().replace("+00:00", "Z")
        updated, delta = _finalize_attempt(db, attempt_row, user_id, mode, "timeout", deadline_iso, inc_revision=True)
        db.execute(
            """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
               VALUES (?, ?, 'finish', NULL, ?, ?)""",
            (str(uuid4()), updated["id"], utc_now(), json.dumps({"reason": "timeout"})),
        )
        return updated, True, delta
    return attempt_row, False, None


def _build_terminal_feedback(db, attempt_row, profile_delta: dict[str, Any] | None = None) -> dict[str, Any]:
    puzzle = _load_puzzle_full(db, attempt_row["puzzle_id"])
    return {
        "themes": puzzle["themes"],
        "theme_labels_vi": [THEME_LABELS_VI.get(t, t) for t in puzzle["themes"]],
        "solution_uci": puzzle["solution_uci"],
        "rating": puzzle["rating"],
        "rating_delta": profile_delta["rating_delta"] if profile_delta else None,
        "rating_after": profile_delta["rating_after"] if profile_delta else None,
    }



def _get_attempt_and_check_owner(db, attempt_id: str, user_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    row = db.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy lượt làm bài.")
    sess = db.execute("SELECT * FROM training_sessions WHERE id = ?", (row["session_id"],)).fetchone()
    if not sess or sess["user_id"] != user_id:
        raise ApiError(403, "FORBIDDEN", "Lượt làm bài không thuộc hồ sơ đang chọn.")
    return dict(row), dict(sess)



class MoveSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    revision: int = Field(ge=0, strict=True)


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: int = Field(ge=1, le=3, strict=True)
    revision: int = Field(ge=0, strict=True)


class FinishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: Literal["abandoned"]
    revision: int = Field(ge=0, strict=True)


class ClientEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=80)
    event_type: Literal["focus", "blur"]
    client_at: str | None = None

    @field_validator("id")
    @classmethod
    def validate_id(cls, value):
        return str(UUID(value))

    @field_validator("client_at")
    @classmethod
    def validate_time(cls, value):
        if value is not None and not _parse_iso(value).tzinfo:
            raise ValueError("Timestamp must include timezone")
        return value


def expired():
    # Return rather than raise so the transaction commits the timeout.
    return JSONResponse(status_code=409, content={"error": {
        "code": "ATTEMPT_TERMINAL", "message": "Lượt đã kết thúc.",
        "request_id": str(uuid4()), "details": {}}})




@router.get("/api/v1/attempts/{attempt_id}")
def get_attempt(attempt_id: str, user: dict[str, Any] = Depends(_require_profile)):
    with transaction(write=True) as db:
        att, sess = _get_attempt_and_check_owner(db, attempt_id, user["id"])
        updated, _timed_out, delta = _maybe_timeout_attempt(db, att, user["id"], sess["mode"])
        data = _public_attempt(dict(updated))
        if updated["status"] != "active" and sess["mode"] == "practice":
            data["feedback"] = _build_terminal_feedback(db, updated, delta)
        elif updated["status"] == "active":
            if updated["hint_count"]:
                data["hint_content"] = db.execute(
                    "SELECT content FROM hint_events WHERE attempt_id=?", (attempt_id,)
                ).fetchone()[0]
            elapsed_ms = int((datetime.now(timezone.utc) - _parse_iso(updated["started_at"])).total_seconds() * 1000)
            data["remaining_seconds"] = max(0, DEADLINE_SECONDS - elapsed_ms // 1000)
        return data


@router.post("/api/v1/attempts/{attempt_id}/moves")
def submit_move(
    attempt_id: str,
    body: MoveSubmission,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/attempts/{attempt_id}/moves"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        att, sess = _get_attempt_and_check_owner(db, attempt_id, user["id"])
        att_updated, timed_out, _ = _maybe_timeout_attempt(db, att, user["id"], sess["mode"])
        if timed_out:
            return expired()
        if att_updated["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(att_updated["revision"]) != body.revision:
            raise ApiError(
                409,
                "REVISION_CONFLICT",
                "Trạng thái bàn cờ đã thay đổi. Hãy tải lại.",
                {"expected_revision": int(att_updated["revision"])},
            )

        board = chess.Board(att_updated["current_fen"])
        try:
            player_move = board.parse_uci(body.uci)
        except ValueError as exc:
            raise ApiError(422, "ILLEGAL_MOVE", "Nước đi không hợp lệ theo luật cờ vua.") from exc

        puzzle = _load_puzzle_full(db, att_updated["puzzle_id"])
        line = puzzle["solution_uci"]
        ply = int(att_updated["next_ply"])
        now_iso = utc_now()
        last_san = board.san(player_move)
        opponent_uci = None
        accepted = False
        profile_delta = None

        if ply < len(line) and player_move.uci() == line[ply]:
            accepted = True
            board.push(player_move)
            ply += 1
            if ply < len(line):
                opponent_uci = line[ply]
                opp_move = board.parse_uci(opponent_uci)
                board.push(opp_move)
                ply += 1
            if ply >= len(line):
                final_status = "solved_no_hint" if int(att_updated["hint_count"]) == 0 else "solved_with_hint"
                updated, profile_delta = _finalize_attempt(
                    db, att_updated, user["id"], sess["mode"], final_status, now_iso,
                    current_fen=board.fen(), next_ply=ply, inc_revision=True,
                )
            else:
                updated = db.execute(
                    """UPDATE attempts SET current_fen=?, next_ply=?, revision=revision+1
                       WHERE id=? RETURNING *""",
                    (board.fen(), ply, attempt_id),
                ).fetchone()
        else:
            updated, profile_delta = _finalize_attempt(
                db, att_updated, user["id"], sess["mode"], "failed", now_iso,
                current_fen=att_updated["current_fen"], next_ply=ply, inc_revision=True,
            )

        db.execute(
            """INSERT INTO move_submissions (id, attempt_id, uci, revision, accepted, opponent_uci, last_san, server_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid4()), attempt_id, body.uci, body.revision, int(accepted), opponent_uci, last_san, now_iso),
        )
        db.execute(
            """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
               VALUES (?, ?, 'move', NULL, ?, ?)""",
            (str(uuid4()), attempt_id, now_iso, json.dumps({"uci": body.uci, "accepted": accepted, "revision": body.revision})),
        )

        result = {
            "attempt": _public_attempt(dict(updated)),
            "accepted": accepted,
            "opponent_uci": opponent_uci,
            "last_san": last_san,
        }
        if updated["status"] != "active" and sess["mode"] == "practice":
            result["feedback"] = _build_terminal_feedback(db, updated, profile_delta)
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 200, result)
        return result


@router.post("/api/v1/attempts/{attempt_id}/hints")
def request_hint(
    attempt_id: str,
    body: HintRequest,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/attempts/{attempt_id}/hints"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        att, sess = _get_attempt_and_check_owner(db, attempt_id, user["id"])
        if sess["mode"] != "practice":
            raise ApiError(409, "ASSESSMENT_HINTS_LOCKED", "Không được phép dùng gợi ý trong bài kiểm tra đánh giá.")
        att_updated, timed_out, _ = _maybe_timeout_attempt(db, att, user["id"], sess["mode"])
        if timed_out:
            return expired()
        if att_updated["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(att_updated["revision"]) != body.revision:
            raise ApiError(409, "REVISION_CONFLICT", "Trạng thái lượt đã thay đổi.", {"expected_revision": int(att_updated["revision"])})
        if body.level != 1:
            raise ApiError(422, "VALIDATION_ERROR", "Phiên bản hiện tại chỉ hỗ trợ gợi ý mức 1 (mô tả chủ đề).")
        if int(att_updated["hint_count"]) >= 1:
            raise ApiError(409, "HINT_LIMIT_REACHED", "Mỗi lượt luyện chỉ được nhận tối đa 1 gợi ý.")

        themes = _load_puzzle_themes(db, att_updated["puzzle_id"])
        chosen_theme = _choose_weakest_theme(db, user["id"], themes)
        content = f"Gợi ý chủ đề — {THEME_LABELS_VI.get(chosen_theme, chosen_theme)}: {THEME_HINTS_VI.get(chosen_theme, '')}"
        now_iso = utc_now()
        hint_id = str(uuid4())
        db.execute(
            "INSERT INTO hint_events (id, attempt_id, level, content, created_at) VALUES (?, ?, 1, ?, ?)",
            (hint_id, attempt_id, content, now_iso),
        )
        updated = db.execute(
            "UPDATE attempts SET hint_count = hint_count + 1, revision = revision + 1 WHERE id = ? RETURNING *",
            (attempt_id,),
        ).fetchone()
        db.execute(
            """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
               VALUES (?, ?, 'hint', NULL, ?, ?)""",
            (str(uuid4()), attempt_id, now_iso, json.dumps({"level": 1})),
        )
        result = {
            "hint": {"id": hint_id, "attempt_id": attempt_id, "level": 1, "created_at": now_iso},
            "content": content,
            "attempt": _public_attempt(dict(updated)),
        }
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 200, result)
        return result


@router.post("/api/v1/attempts/{attempt_id}/finish")
def finish_attempt(
    attempt_id: str,
    body: FinishRequest,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/attempts/{attempt_id}/finish"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        att, sess = _get_attempt_and_check_owner(db, attempt_id, user["id"])
        att_updated, timed_out, delta = _maybe_timeout_attempt(db, att, user["id"], sess["mode"])
        if timed_out:
            data = _public_attempt(dict(att_updated))
            if sess["mode"] == "practice":
                data["feedback"] = _build_terminal_feedback(db, att_updated, delta)
            _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 200, data)
            return data
        if att_updated["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.")
        if int(att_updated["revision"]) != body.revision:
            raise ApiError(409, "REVISION_CONFLICT", "Trạng thái lượt đã thay đổi.", {"expected_revision": int(att_updated["revision"])})

        now_iso = utc_now()
        updated, delta = _finalize_attempt(db, att_updated, user["id"], sess["mode"], "abandoned", now_iso, inc_revision=True)
        db.execute(
            """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
               VALUES (?, ?, 'finish', NULL, ?, ?)""",
            (str(uuid4()), attempt_id, now_iso, json.dumps({"reason": body.reason})),
        )
        data = _public_attempt(dict(updated))
        if sess["mode"] == "practice":
            data["feedback"] = _build_terminal_feedback(db, updated, delta)
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 200, data)
        return data


@router.post("/api/v1/attempts/{attempt_id}/events", status_code=201)
def post_event(
    attempt_id: str,
    body: ClientEvent,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/attempts/{attempt_id}/events"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        att, sess = _get_attempt_and_check_owner(db, attempt_id, user["id"])
        if not user["consent"] or not att["consent_at_start"] or sess["mode"] != "practice":
            raise ApiError(403, "FORBIDDEN", "Không thu sự kiện cho lượt này.")
        updated, _, _ = _maybe_timeout_attempt(db, att, user["id"], sess["mode"])
        if updated["status"] != "active":
            return expired()
        now_iso = utc_now()
        existing = db.execute("SELECT * FROM interaction_events WHERE id = ?", (body.id,)).fetchone()
        if existing and (existing["attempt_id"] != attempt_id or existing["event_type"] != body.event_type
                         or existing["client_at"] != body.client_at):
            raise ApiError(409, "KEY_REUSED", "Mã sự kiện đã được sử dụng.")
        if existing:
            result = {
                "id": existing["id"],
                "attempt_id": existing["attempt_id"],
                "event_type": existing["event_type"],
                "client_at": existing["client_at"],
                "server_at": existing["server_at"],
                "payload": json.loads(existing["payload"]),
            }
            _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 201, result)
            return result

        db.execute(
            """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (body.id, attempt_id, body.event_type, body.client_at, now_iso, json.dumps({})),
        )
        result = {
            "id": body.id,
            "attempt_id": attempt_id,
            "event_type": body.event_type,
            "client_at": body.client_at,
            "server_at": now_iso,
            "payload": {},
        }
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 201, result)
        return result
