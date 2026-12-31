"""TV2 standalone host. A full application can mount attempts.router directly."""
from contextlib import asynccontextmanager
import json
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from .attempts import ApiError, api_error_handler, router, _maybe_timeout_attempt
from .storage import hash_token, transaction, utc_now

ROOT = Path(__file__).parent
CATALOG = json.loads((ROOT / "puzzles.json").read_text(encoding="utf8"))
DEMO = "tv2-local-demo"


@asynccontextmanager
async def lifespan(_app):
    with transaction() as db:
        db.executescript((ROOT / "db/schema.sql").read_text(encoding="utf8"))
        db.execute("BEGIN IMMEDIATE")
        now = utc_now()
        db.execute("INSERT OR IGNORE INTO devices VALUES (?,?,?)", (DEMO, hash_token(DEMO), now))
        db.execute("""INSERT OR IGNORE INTO users
            (id,device_id,display_name,consent,profile_token_hash,created_at)
            VALUES (?,?,?,0,?,?)""", (DEMO, DEMO, "Demo", hash_token(DEMO), now))
        db.execute("INSERT OR IGNORE INTO training_sessions VALUES (?,?, 'practice','active',?,NULL)",
                   (DEMO, DEMO, now))
        for item in CATALOG:
            db.execute("INSERT OR IGNORE INTO puzzles VALUES (?, 'lichess-tv2',?,?,?,?,?)",
                       (item["id"], item["fen"], json.dumps(item["solution_uci"]), item["rating"],
                        item["position_group"], item["source_url"]))
            db.executemany("INSERT OR IGNORE INTO puzzle_themes VALUES (?,?)",
                           [(item["id"], theme) for theme in item["themes"]])
    yield


app = FastAPI(title="ChessMentor Training", lifespan=lifespan)
app.add_exception_handler(ApiError, api_error_handler)
app.include_router(router)


def latest(db):
    row = db.execute("SELECT * FROM attempts WHERE session_id=? ORDER BY rowid DESC LIMIT 1",
                     (DEMO,)).fetchone()
    if row:
        row, _, _ = _maybe_timeout_attempt(db, row, DEMO, "practice")
        puzzle = db.execute("SELECT id,fen,rating FROM puzzles WHERE id=?", (row["puzzle_id"],)).fetchone()
        return {"id": row["id"], "status": row["status"], "puzzle": dict(puzzle)}


@app.get("/api/demo/training")
def current():
    with transaction() as db:
        return latest(db)


@app.post("/api/demo/training/next")
def next_puzzle():
    with transaction() as db:
        last = latest(db)
        if last and last["status"] == "active":
            return last
        used = {r[0] for r in db.execute("SELECT puzzle_id FROM attempts WHERE session_id=?", (DEMO,))}
        item = next((p for p in CATALOG if p["id"] not in used), None)
        if item is None:
            raise HTTPException(409, "Đã luyện hết kho bài thử.")
        now, rec = utc_now(), str(uuid4())
        db.execute("""INSERT INTO recommendations VALUES
            (?,?,?,NULL,'demo','demo','{}',0.5,'fallback',?)""", (rec, DEMO, item["id"], now))
        db.execute("""INSERT INTO attempts (id,session_id,recommendation_id,puzzle_id,status,
            started_at,current_fen,source,consent_at_start) VALUES (?,?,?,?,'active',?,?,'synthetic',0)""",
                   (str(uuid4()), DEMO, rec, item["id"], now, item["fen"]))
        return latest(db)
