"""Week-one training service using a local demo profile and a fixed puzzle queue."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

import chess
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="ChessMentor Training")
CATALOG = json.loads(Path(__file__).with_name("puzzles.json").read_text(encoding="utf-8"))
PUZZLES = {item["id"]: item for item in CATALOG}
DB_PATH = Path(os.getenv("CHESSMENTOR_DB", str(Path(__file__).resolve().parents[2] / "data/private/week1.sqlite")))
ROUTE = "/api/demo/training"

def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

@contextmanager
def transaction():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            id TEXT PRIMARY KEY, puzzle_id TEXT NOT NULL UNIQUE, current_fen TEXT NOT NULL,
            started_at TEXT NOT NULL, ended_at TEXT, status TEXT NOT NULL,
            revision INTEGER NOT NULL DEFAULT 0, next_ply INTEGER NOT NULL DEFAULT 0,
            last_uci TEXT, last_opponent_uci TEXT
        )""")
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    finally:
        db.close()

def check_deadline(db, row):
    if row is None or row["status"] != "active":
        return row
    start = datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
    if (datetime.now(timezone.utc) - start).total_seconds() < 300:
        return row
    return db.execute(
        "UPDATE attempts SET status='timeout', ended_at=?, revision=revision+1, "
        "last_uci=NULL, last_opponent_uci=NULL WHERE id=? RETURNING *",
        (now(), row["id"]),
    ).fetchone()


def public_attempt(row):
    attempt = dict(row)
    attempt.pop("last_uci")
    attempt.pop("last_opponent_uci")
    puzzle = PUZZLES[row["puzzle_id"]]
    return {**attempt, "puzzle": {key: puzzle[key] for key in ("id", "fen", "rating", "themes")}}

@app.get(ROUTE)
def current():
    with transaction() as db:
        row = db.execute("SELECT * FROM attempts ORDER BY rowid DESC LIMIT 1").fetchone()
        return public_attempt(check_deadline(db, row)) if row else None

@app.post(ROUTE + "/next")
def next_puzzle():
    with transaction() as db:
        active = db.execute("SELECT * FROM attempts WHERE status = 'active'").fetchone()
        active = check_deadline(db, active)
        if active:
            return public_attempt(active)
        used = {row[0] for row in db.execute("SELECT puzzle_id FROM attempts")}
        puzzle = next((item for item in CATALOG if item["id"] not in used), None)
        if puzzle is None:
            raise HTTPException(409, "Đã luyện hết kho bài thử")
        row = db.execute(
            """INSERT INTO attempts(id,puzzle_id,current_fen,started_at,status)
            VALUES (?,?,?,?,'active') RETURNING *""",
            (str(uuid4()), puzzle["id"], puzzle["fen"], now()),
        ).fetchone()
        return public_attempt(row)

class Move(BaseModel):
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    revision: int = Field(ge=0, strict=True)

@app.post(ROUTE + "/{attempt_id}/moves")
def submit(attempt_id: str, move: Move):
    with transaction() as db:
        row = db.execute("SELECT * FROM attempts WHERE id=?", (attempt_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Không tìm thấy lượt luyện")
        row = check_deadline(db, row)
        if row["status"] == "timeout":
            return {"attempt": public_attempt(row), "opponent_uci": None}
        if row["revision"] == move.revision + 1 and row["last_uci"] == move.uci:
            return {"attempt": public_attempt(row), "opponent_uci": row["last_opponent_uci"]}
        if row["status"] != "active" or row["revision"] != move.revision:
            raise HTTPException(409, "Lượt luyện đã thay đổi. Hãy tải lại.")
        board = chess.Board(row["current_fen"])
        try:
            player_move = board.parse_uci(move.uci)
        except ValueError as exc:
            raise HTTPException(422, "Nước đi không hợp lệ") from exc
        line = PUZZLES[row["puzzle_id"]]["solution_uci"]
        ply = row["next_ply"]
        opponent = None
        status = "failed"
        if player_move.uci() == line[ply]:
            board.push(player_move)
            ply += 1
            if ply < len(line):
                opponent = line[ply]
                board.push_uci(opponent)
                ply += 1
            status = "solved_no_hint" if ply == len(line) else "active"
        updated = db.execute(
            """UPDATE attempts SET current_fen=?, revision=revision+1, next_ply=?,
            status=?, ended_at=?, last_uci=?, last_opponent_uci=? WHERE id=? RETURNING *""",
            (board.fen(), ply, status, None if status == "active" else now(), move.uci, opponent, attempt_id),
        ).fetchone()
        return {"attempt": public_attempt(updated), "opponent_uci": opponent}
