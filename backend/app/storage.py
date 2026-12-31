"""SQLite connection shared by the demo and the attempt router."""
import hashlib
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def hash_token(value):
    return hashlib.sha256(value.encode()).hexdigest()


@contextmanager
def transaction(write=True):
    default = Path(__file__).resolve().parents[2] / "data/private/training-v1.sqlite"
    path = Path(os.getenv("CHESSMENTOR_DB", default))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    finally:
        db.close()
