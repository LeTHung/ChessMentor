"""TV2 standalone host. A full application can mount sessions.router and attempts.router directly."""
from contextlib import asynccontextmanager
import json
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from .attempts import (
    _finalize_attempt,
    _load_puzzle_full,
    _maybe_timeout_attempt,
    public_puzzle,
    register_error_handlers,
    router as attempts_router,
    set_attempt_finalizer,
)
from .ml.features import apply_attempt_to_profile
from .ml_routes import router as ml_router
from .sessions import router as sessions_router, session_summary
from .storage import hash_token, init_db, transaction, utc_now

ROOT = Path(__file__).parent
CATALOG = json.loads((ROOT / "puzzles.json").read_text(encoding="utf-8"))
DEMO = "tv2-local-demo"
DEFAULT_THEME_STATS = {
    "fork": {"alpha": 1.0, "beta": 1.0, "count": 0},
    "pin": {"alpha": 1.0, "beta": 1.0, "count": 0},
    "mate": {"alpha": 1.0, "beta": 1.0, "count": 0},
}


def _ensure_demo_rows(db) -> None:
    now = utc_now()
    db.execute("INSERT OR IGNORE INTO devices VALUES (?,?,?)", (DEMO, hash_token(DEMO), now))
    db.execute(
        """INSERT OR IGNORE INTO users
           (id, device_id, display_name, consent, profile_token_hash, created_at)
           VALUES (?, ?, ?, 0, ?, ?)""",
        (DEMO, DEMO, "Demo", hash_token(DEMO), now),
    )
    db.execute(
        """INSERT OR IGNORE INTO learner_profiles (user_id, rating, theme_stats, updated_at)
           VALUES (?, 1200.0, ?, ?)""",
        (DEMO, json.dumps(DEFAULT_THEME_STATS), now),
    )
    db.execute(
        """INSERT OR IGNORE INTO training_sessions (id, user_id, mode, status, started_at, ended_at)
           VALUES (?, ?, 'practice', 'active', ?, NULL)""",
        (DEMO, DEMO, now),
    )


@asynccontextmanager
async def lifespan(_app):
    init_db()
    set_attempt_finalizer(apply_attempt_to_profile)
    with transaction() as db:
        _ensure_demo_rows(db)
    yield


app = FastAPI(title="ChessMentor Training", lifespan=lifespan)
register_error_handlers(app)
app.include_router(sessions_router)
app.include_router(attempts_router)
app.include_router(ml_router)


def _demo_probability(db, rating: int) -> float:
    row = db.execute("SELECT rating FROM learner_profiles WHERE user_id = ?", (DEMO,)).fetchone()
    learner_rating = float(row["rating"]) if row else 1200.0
    p = 1.0 / (1.0 + 10.0 ** ((float(rating) - learner_rating) / 400.0))
    return round(max(0.0, min(1.0, p)), 4)


def latest(db):
    row = db.execute(
        "SELECT * FROM attempts WHERE session_id = ? ORDER BY rowid DESC LIMIT 1",
        (DEMO,),
    ).fetchone()
    if not row:
        return None
    row, _, _ = _maybe_timeout_attempt(db, dict(row), DEMO, "practice")
    puzzle = _load_puzzle_full(db, row["puzzle_id"])
    rec = db.execute(
        "SELECT predicted_probability, reason, model_version_id, policy_version FROM recommendations WHERE id = ?",
        (row["recommendation_id"],),
    ).fetchone()
    prob = float(rec["predicted_probability"]) if rec else _demo_probability(db, puzzle["rating"])
    summary = session_summary(db, DEMO)
    return {
        "id": row["id"],
        "status": row["status"],
        "puzzle": public_puzzle(puzzle, reveal_themes=False),
        "recommendation": {
            "predicted_probability": prob,
            "reason": rec["reason"] if rec else "fallback",
            "model_version_id": rec["model_version_id"] if rec else None,
            "policy_version": rec["policy_version"] if rec else "baseline-v1",
        },
        "explanation": (
            f"Dự phòng Elo Baseline: xác suất tự giải ước lượng {round(prob * 100)}% "
            "(hồ sơ mẫu chọn bài theo thứ tự cố định, tách khỏi bộ đề A/B)."
        ),
        "used_fallback": True,
        "completed_count": summary["total_attempts"],
        "session_summary": summary,
    }


@app.get("/api/demo/training")
def current():
    with transaction() as db:
        _ensure_demo_rows(db)
        return latest(db)


@app.post("/api/demo/training/next")
def next_puzzle():
    with transaction() as db:
        _ensure_demo_rows(db)
        db.execute("UPDATE training_sessions SET status = 'active', ended_at = NULL WHERE id = ?", (DEMO,))
        last = latest(db)
        if last and last["status"] == "active":
            return last
        used = {r[0] for r in db.execute("SELECT puzzle_id FROM attempts WHERE session_id = ?", (DEMO,))}
        reserved = {r[0] for r in db.execute("SELECT puzzle_id FROM assessment_sets")}
        item = next((p for p in CATALOG if p["id"] not in used and p["id"] not in reserved), None)
        if item is None:
            raise HTTPException(409, "Đã luyện hết kho bài thử.")
        now, rec = utc_now(), str(uuid4())
        prob = _demo_probability(db, item["rating"])
        db.execute(
            """INSERT INTO recommendations
               (id, session_id, puzzle_id, model_version_id, policy_version,
                feature_schema_version, feature_snapshot, predicted_probability, reason, created_at)
               VALUES (?, ?, ?, NULL, 'baseline-v1', 'features-v1', '{}', ?, 'fallback', ?)""",
            (rec, DEMO, item["id"], prob, now),
        )
        db.execute(
            """INSERT INTO attempts (id, session_id, recommendation_id, puzzle_id, status,
               started_at, current_fen, source, consent_at_start)
               VALUES (?, ?, ?, ?, 'active', ?, ?, 'synthetic', 0)""",
            (str(uuid4()), DEMO, rec, item["id"], now, item["fen"]),
        )
        return latest(db)


@app.post("/api/demo/training/end")
def end_demo_session():
    with transaction() as db:
        _ensure_demo_rows(db)
        now = utc_now()
        active_rows = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active'",
            (DEMO,),
        ).fetchall()
        for row in active_rows:
            updated, timed_out, _ = _maybe_timeout_attempt(db, dict(row), DEMO, "practice")
            if not timed_out and updated["status"] == "active":
                _finalize_attempt(db, updated, DEMO, "practice", "abandoned", now, inc_revision=True)
                db.execute(
                    """INSERT INTO interaction_events (id, attempt_id, event_type, client_at, server_at, payload)
                       VALUES (?, ?, 'finish', NULL, ?, ?)""",
                    (str(uuid4()), updated["id"], now, json.dumps({"reason": "session_end"})),
                )
        db.execute(
            "UPDATE training_sessions SET status = 'completed', ended_at = ? WHERE id = ?",
            (now, DEMO),
        )
        return {"status": "completed", "ended_at": now, "session_summary": session_summary(db, DEMO)}
