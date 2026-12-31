"""CLI helper to bootstrap or rotate a local device token in SQLite.

Stores ONLY the SHA-256 hex digest in ``devices.token_hash`` (never plaintext).

Usage:
    python -m backend.app.tv1.bootstrap_device
    python -m backend.app.tv1.bootstrap_device --rotate
    python -m backend.app.tv1.bootstrap_device --token my-custom-device-token
"""

from __future__ import annotations

import argparse
from pathlib import Path
import secrets
from uuid import uuid4

from .db import get_db_path, init_db, sha256_hex, transaction, utc_now


def register_device_token(
    token: str | None = None,
    *,
    rotate: bool = False,
    db_path: Path | None = None,
) -> tuple[str, str]:
    """Ensure ``token`` (or a newly generated opaque token) is registered in ``devices``.

    Returns ``(device_id, plaintext_token)``. Only the SHA-256 hash is persisted.
    """
    raw_token = token.strip() if token else secrets.token_urlsafe(24)
    if not raw_token:
        raise ValueError("Device token must not be empty.")
    target_db = db_path or get_db_path()
    init_db(target_db)
    token_hash = sha256_hex(raw_token)
    with transaction(target_db) as db:
        existing = db.execute(
            "SELECT id FROM devices WHERE token_hash = ?", (token_hash,)
        ).fetchone()
        if existing is not None:
            return str(existing["id"]), raw_token
        if rotate:
            device_id = str(uuid4())
            db.execute(
                "INSERT INTO devices(id, token_hash, created_at) VALUES (?, ?, ?)",
                (device_id, token_hash, utc_now()),
            )
            return device_id, raw_token
        device_id = str(uuid4())
        db.execute(
            "INSERT INTO devices(id, token_hash, created_at) VALUES (?, ?, ?)",
            (device_id, token_hash, utc_now()),
        )
        return device_id, raw_token


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bootstrap or rotate a local ChessMentor device token (stores SHA-256 hash only)."
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Optional explicit device token string; otherwise generates a random token.",
    )
    parser.add_argument(
        "--rotate",
        action="store_true",
        help="Register an additional/rotated device token hash.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Optional override path to SQLite DB (defaults to CHESSMENTOR_DB or training-v1.sqlite).",
    )
    args = parser.parse_args(argv)
    db_path = Path(args.db) if args.db else None
    device_id, raw_token = register_device_token(args.token, rotate=args.rotate, db_path=db_path)
    print(f"device_id={device_id}")
    print(f"device_token={raw_token}")
    print(f"Set CHESSMENTOR_DEVICE_TOKEN or paste into the Learner screen config panel.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
