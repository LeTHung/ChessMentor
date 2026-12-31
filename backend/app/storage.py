"""SQLite connection and initialization shared by the TV2 modules and host app."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3

APP_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = APP_DIR.parents[1] / "data/private/training-v1.sqlite"
SCHEMA_PATH = APP_DIR / "db/schema.sql"
PUZZLES_PATH = APP_DIR / "puzzles.json"
ASSESSMENT_SETS_PATH = APP_DIR / "assessment_sets.json"


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def hash_token(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def get_db_path(db_path: Path | str | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    return Path(os.getenv("CHESSMENTOR_DB", DEFAULT_DB_PATH))


def _connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=10000")
    return db


@contextmanager
def transaction(write=True):
    db = _connect(get_db_path())
    try:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db(db_path: Path | str | None = None, seed_catalog: bool = True, dataset_version: str = "lichess-tv2") -> Path:
    """Initialize the 17-table SQLite schema and optionally seed puzzles and Form A/B sets."""
    path = get_db_path(db_path)
    db = _connect(path)
    try:
        db.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if seed_catalog and PUZZLES_PATH.exists():
            db.execute("BEGIN IMMEDIATE")
            catalog = json.loads(PUZZLES_PATH.read_text(encoding="utf-8"))
            for item in catalog:
                db.execute(
                    """INSERT OR IGNORE INTO puzzles
                       (id, dataset_version, fen, solution_uci, rating, position_group, source_url)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        item["id"],
                        item.get("dataset_version", dataset_version),
                        item["fen"],
                        json.dumps(item["solution_uci"]),
                        int(item["rating"]),
                        item["position_group"],
                        item["source_url"],
                    ),
                )
                db.executemany(
                    "INSERT OR IGNORE INTO puzzle_themes (puzzle_id, theme) VALUES (?, ?)",
                    [(item["id"], theme) for theme in item["themes"]],
                )
            if ASSESSMENT_SETS_PATH.exists():
                assessment = json.loads(ASSESSMENT_SETS_PATH.read_text(encoding="utf-8"))
                for form_code in ("A", "B"):
                    for entry in assessment.get(form_code, []):
                        entry_id = entry.get("id") or f"{form_code}:{entry['position_order']}"
                        db.execute(
                            """INSERT OR IGNORE INTO assessment_sets
                               (id, form_code, position_order, primary_theme, puzzle_id)
                               VALUES (?, ?, ?, ?, ?)""",
                            (
                                entry_id,
                                entry["form_code"],
                                int(entry["position_order"]),
                                entry["primary_theme"],
                                entry["puzzle_id"],
                            ),
                        )
            db.commit()
    except Exception:
        if db.in_transaction:
            db.rollback()
        raise
    finally:
        db.close()
    return path
