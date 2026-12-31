"""SQLite storage layer for TV1 aligned with canonical 17-table schema.sql."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from typing import Iterator
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = Path(__file__).resolve().parents[1] / "db" / "schema.sql"
DEFAULT_DB_PATH = REPO_ROOT / "data" / "private" / "training-v1.sqlite"
DEFAULT_ASSESSMENT_PATH = REPO_ROOT / "data" / "manifests" / "assessment_sets_v1.json"
DEFAULT_DEVICE_TOKEN = "chessmentor-local-device"

THEMES = ("fork", "pin", "mate")


def utc_now() -> str:
    """Return UTC ISO8601 timestamp ending with Z (millisecond precision)."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_utc(value: str) -> datetime:
    """Parse an ISO8601 UTC timestamp string ending with Z or offset."""
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone (UTC Z)")
    return dt.astimezone(timezone.utc)


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def initial_theme_stats() -> dict[str, dict[str, float | int]]:
    return {theme: {"alpha": 1.0, "beta": 1.0, "count": 0} for theme in THEMES}


def get_db_path() -> Path:
    return Path(os.getenv("CHESSMENTOR_DB", str(DEFAULT_DB_PATH)))


def get_device_token() -> str:
    return os.getenv("CHESSMENTOR_DEVICE_TOKEN", DEFAULT_DEVICE_TOKEN)


def get_assessment_path() -> Path:
    return Path(os.getenv("CHESSMENTOR_ASSESSMENT_MANIFEST", str(DEFAULT_ASSESSMENT_PATH)))


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def transaction(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None, assessment_path: Path | None = None) -> None:
    """Apply canonical 17-table schema.sql, ensure local device hash, and seed A/B sets."""
    path = db_path or get_db_path()
    manifest = assessment_path or get_assessment_path()
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = connect(path)
    try:
        conn.executescript(schema_sql)
        conn.execute("BEGIN IMMEDIATE")
        # Ensure default local device exists (stores ONLY SHA-256 hash)
        token_hash = sha256_hex(get_device_token())
        existing = conn.execute(
            "SELECT id FROM devices WHERE token_hash = ?", (token_hash,)
        ).fetchone()
        if existing is None:
            conn.execute(
                "INSERT INTO devices(id, token_hash, created_at) VALUES (?, ?, ?)",
                (str(uuid4()), token_hash, utc_now()),
            )
        # Seed A/B assessment sets idempotently using canonical 5-column schema
        if manifest.exists():
            items = json.loads(manifest.read_text(encoding="utf-8"))
            for item in items:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO puzzles(
                        id, dataset_version, fen, solution_uci, rating, position_group, source_url
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["id"],
                        item["dataset_version"],
                        item["fen"],
                        json.dumps(item["solution_uci"]),
                        int(item["rating"]),
                        item["position_group"],
                        item["source_url"],
                    ),
                )
                for theme in item["themes"]:
                    conn.execute(
                        "INSERT OR IGNORE INTO puzzle_themes(puzzle_id, theme) VALUES (?, ?)",
                        (item["id"], theme),
                    )
                form_code = item["form_code"]
                pos_order = int(item["position_order"])
                primary_theme = item["themes"][0]
                set_id = f"set:{form_code}:{pos_order:02d}"
                conn.execute(
                    """
                    INSERT OR IGNORE INTO assessment_sets(
                        id, form_code, position_order, primary_theme, puzzle_id
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (set_id, form_code, pos_order, primary_theme, item["id"]),
                )
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
