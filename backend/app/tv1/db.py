"""SQLite storage layer for TV1 (Learner profiles, A/B assessments, progress)."""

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
DEFAULT_DB_PATH = REPO_ROOT / "data" / "private" / "chessmentor_tv1.sqlite"
DEFAULT_ASSESSMENT_PATH = REPO_ROOT / "data" / "manifests" / "assessment_sets_v1.json"
DEFAULT_DEVICE_TOKEN = "chessmentor-local-device"

THEMES = ("fork", "pin", "mate")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS devices (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
    display_name TEXT NOT NULL CHECK(length(display_name) BETWEEN 1 AND 40),
    consent INTEGER NOT NULL CHECK(consent IN (0, 1)),
    pretest_form TEXT NOT NULL CHECK(pretest_form IN ('A', 'B')),
    experiment_group TEXT NOT NULL DEFAULT 'personalized' CHECK(experiment_group IN ('personalized', 'fixed')),
    profile_token_hash TEXT UNIQUE,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_users_device_id ON users(device_id);

CREATE TABLE IF NOT EXISTS learner_profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    rating REAL NOT NULL DEFAULT 1200.0,
    theme_stats TEXT NOT NULL CHECK(json_valid(theme_stats)),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS puzzles (
    id TEXT PRIMARY KEY,
    dataset_version TEXT NOT NULL,
    fen TEXT NOT NULL,
    solution_uci TEXT NOT NULL CHECK(json_valid(solution_uci)),
    rating INTEGER NOT NULL,
    position_group TEXT NOT NULL,
    source_url TEXT NOT NULL,
    UNIQUE(dataset_version, id),
    UNIQUE(dataset_version, position_group)
);
CREATE INDEX IF NOT EXISTS idx_puzzles_rating ON puzzles(rating);

CREATE TABLE IF NOT EXISTS puzzle_themes (
    puzzle_id TEXT NOT NULL REFERENCES puzzles(id) ON DELETE CASCADE,
    theme TEXT NOT NULL,
    PRIMARY KEY(puzzle_id, theme)
);
CREATE INDEX IF NOT EXISTS idx_puzzle_themes_theme ON puzzle_themes(theme, puzzle_id);

CREATE TABLE IF NOT EXISTS assessment_sets (
    form_code TEXT NOT NULL CHECK(form_code IN ('A', 'B')),
    position_order INTEGER NOT NULL CHECK(position_order BETWEEN 1 AND 12),
    puzzle_id TEXT NOT NULL UNIQUE REFERENCES puzzles(id) ON DELETE RESTRICT,
    PRIMARY KEY(form_code, position_order)
);

CREATE TABLE IF NOT EXISTS training_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mode TEXT NOT NULL CHECK(mode IN ('practice', 'assessment_pre', 'assessment_post')),
    status TEXT NOT NULL CHECK(status IN ('active', 'completed')),
    started_at TEXT NOT NULL,
    ended_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_started ON training_sessions(user_id, started_at);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES training_sessions(id) ON DELETE CASCADE,
    puzzle_id TEXT NOT NULL REFERENCES puzzles(id) ON DELETE RESTRICT,
    model_version_id TEXT,
    policy_version TEXT NOT NULL,
    feature_schema_version TEXT NOT NULL,
    feature_snapshot TEXT NOT NULL CHECK(json_valid(feature_snapshot)),
    predicted_probability REAL NOT NULL CHECK(predicted_probability BETWEEN 0.0 AND 1.0),
    reason TEXT NOT NULL CHECK(reason IN ('weakness', 'explore', 'assessment', 'fallback')),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_recs_session_created ON recommendations(session_id, created_at);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES training_sessions(id) ON DELETE CASCADE,
    recommendation_id TEXT NOT NULL UNIQUE REFERENCES recommendations(id) ON DELETE CASCADE,
    puzzle_id TEXT NOT NULL REFERENCES puzzles(id) ON DELETE RESTRICT,
    model_version_id TEXT,
    status TEXT NOT NULL CHECK(status IN ('active', 'solved_no_hint', 'solved_with_hint', 'failed', 'abandoned', 'timeout')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_ms INTEGER CHECK(duration_ms IS NULL OR duration_ms >= 0),
    hint_count INTEGER NOT NULL DEFAULT 0 CHECK(hint_count >= 0),
    revision INTEGER NOT NULL DEFAULT 0 CHECK(revision >= 0),
    current_fen TEXT NOT NULL,
    next_ply INTEGER NOT NULL DEFAULT 0 CHECK(next_ply >= 0),
    label INTEGER CHECK(label IS NULL OR label IN (0, 1)),
    source TEXT NOT NULL CHECK(source IN ('real', 'synthetic')),
    consent_at_start INTEGER NOT NULL CHECK(consent_at_start IN (0, 1)),
    CHECK(
        (status = 'active' AND ended_at IS NULL AND duration_ms IS NULL AND label IS NULL)
        OR
        (status != 'active' AND ended_at IS NOT NULL AND duration_ms IS NOT NULL AND label IS NOT NULL AND ended_at >= started_at)
    ),
    CHECK(
        (status = 'solved_no_hint' AND hint_count = 0 AND label = 1)
        OR
        (status != 'solved_no_hint' AND (status = 'active' OR label = 0))
    )
);
CREATE INDEX IF NOT EXISTS idx_attempts_session_started ON attempts(session_id, started_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_attempts_one_active_per_session
    ON attempts(session_id) WHERE status = 'active';

CREATE TABLE IF NOT EXISTS move_submissions (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    uci TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK(revision >= 0),
    accepted INTEGER NOT NULL CHECK(accepted IN (0, 1)),
    server_at TEXT NOT NULL,
    UNIQUE(attempt_id, revision)
);

CREATE TABLE IF NOT EXISTS interaction_events (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    event_type TEXT NOT NULL CHECK(event_type IN ('move', 'hint', 'finish', 'focus', 'blur')),
    client_at TEXT,
    server_at TEXT NOT NULL,
    payload TEXT NOT NULL CHECK(json_valid(payload))
);
CREATE INDEX IF NOT EXISTS idx_events_attempt_server ON interaction_events(attempt_id, server_at);

CREATE TABLE IF NOT EXISTS hint_events (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 3),
    created_at TEXT NOT NULL,
    UNIQUE(attempt_id, level)
);

CREATE TABLE IF NOT EXISTS idempotency_records (
    principal TEXT NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response TEXT NOT NULL CHECK(json_valid(response)),
    status_code INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    PRIMARY KEY(principal, method, path, key)
);
CREATE INDEX IF NOT EXISTS idx_idempotency_expires ON idempotency_records(expires_at);

CREATE TABLE IF NOT EXISTS deletion_tombstones (
    pseudonym_hash TEXT PRIMARY KEY,
    deleted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tombstones_deleted ON deletion_tombstones(deleted_at);
"""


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
    """Create schema, ensure local device token hash exists, and seed A/B assessment sets."""
    path = db_path or get_db_path()
    manifest = assessment_path or get_assessment_path()
    conn = connect(path)
    try:
        conn.executescript(SCHEMA_SQL)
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
        # Seed A/B assessment sets idempotently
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
                conn.execute(
                    """
                    INSERT OR IGNORE INTO assessment_sets(form_code, position_order, puzzle_id)
                    VALUES (?, ?, ?)
                    """,
                    (item["form_code"], int(item["position_order"]), item["id"]),
                )
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
