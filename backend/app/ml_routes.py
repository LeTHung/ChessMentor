"""TV3 API routes: recommendations, active model, and admin training runs (+ local admin helpers).

Canonical contract routes (contracts/v1.json v1.0.0):
  - POST /api/v1/sessions/{session_id}/recommendations
  - GET  /api/v1/models/active
  - POST /api/v1/admin/training-runs
  - GET  /api/v1/admin/training-runs/{run_id}

Local host helper routes for Admin ML UI (outside v1.0.0, mirror TV2 /api/demo/training*):
  - GET  /api/admin/overview
  - POST /api/admin/models/{model_id}/activate
"""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import threading
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .attempts import (
    DEADLINE_SECONDS,
    ApiError,
    _check_idempotency,
    _extract_bearer,
    _load_puzzle_full,
    _maybe_timeout_attempt,
    _parse_iso,
    _public_attempt,
    _require_profile,
    _save_idempotency,
    public_puzzle,
)
from .ml.features import (
    DEFAULT_RATING,
    FEATURE_SCHEMA_VERSION,
    build_features,
    default_theme_stats,
    update_elo,
)
from .ml.predictor import load_active_model_handle, predict_batch
from .ml.selector import (
    COOLDOWN_DAYS,
    filter_candidates,
    fixed_rating_band,
    select,
    select_assessment_puzzle,
)
from .ml.trainer import activate_model_atomic, rollback_model, train
from .sessions import _get_session_and_check_owner, _public_recommendation
from .storage import transaction, utc_now

router = APIRouter()
_TRAINING_LOCK = threading.Lock()


class TrainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_version: str = Field(min_length=1, max_length=100)
    cutoff_at: str
    seed: int = Field(default=42, strict=True)

    @field_validator("cutoff_at")
    @classmethod
    def validate_cutoff(cls, value: str) -> str:
        dt = _parse_iso(value)
        if dt.tzinfo is None:
            raise ValueError("cutoff_at must include timezone.")
        return value


def _get_admin_token() -> str:
    return os.getenv("CHESSMENTOR_ADMIN_TOKEN", "tv3-local-admin-token")


def _require_admin(
    authorization: str | None = Header(default=None),
    x_admin_token: str | None = Header(default=None),
) -> str:
    token = x_admin_token or _extract_bearer(authorization)
    expected = _get_admin_token()
    if not token or not hmac.compare_digest(token, expected):
        raise ApiError(401, "UNAUTHORIZED", "Mã quản trị (admin token) không hợp lệ.")
    return "admin"


def _public_model(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    metrics_val = None
    if row.get("metrics"):
        metrics_val = json.loads(row["metrics"]) if isinstance(row["metrics"], str) else row["metrics"]
    return {
        "id": row["id"],
        "training_run_id": row["training_run_id"],
        "feature_schema_version": row["feature_schema_version"],
        "dataset_version": row["dataset_version"],
        "artifact_sha256": row["artifact_sha256"],
        "status": row["status"],
        "created_at": row["created_at"],
        "metrics": metrics_val,
    }


def _public_run(row: dict[str, Any]) -> dict[str, Any]:
    metrics_val = None
    if row.get("metrics"):
        metrics_val = json.loads(row["metrics"]) if isinstance(row["metrics"], str) else row["metrics"]
    return {
        "id": row["id"],
        "status": row["status"],
        "dataset_version": row["dataset_version"],
        "cutoff_at": row["cutoff_at"],
        "seed": int(row["seed"]),
        "metrics": metrics_val,
        "reason": row["reason"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }


def _deterministic_seed(session_id: str, attempt_index: int) -> int:
    raw = f"{session_id}:{attempt_index}".encode("utf-8")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "big")


def _load_practice_candidates(db) -> list[dict[str, Any]]:
    rows = db.execute("SELECT id, dataset_version, fen, solution_uci, rating, position_group, source_url FROM puzzles").fetchall()
    theme_rows = db.execute("SELECT puzzle_id, theme FROM puzzle_themes").fetchall()
    themes_map: dict[str, list[str]] = {}
    for tr in theme_rows:
        themes_map.setdefault(tr["puzzle_id"], []).append(tr["theme"])
    candidates: list[dict[str, Any]] = []
    for r in rows:
        t_list = sorted(themes_map.get(r["id"], []))
        if not t_list:
            continue
        candidates.append(
            {
                "id": r["id"],
                "dataset_version": r["dataset_version"],
                "fen": r["fen"],
                "solution_uci": json.loads(r["solution_uci"]),
                "rating": int(r["rating"]),
                "position_group": r["position_group"],
                "source_url": r["source_url"],
                "themes": t_list,
            }
        )
    return candidates


def _load_user_prior_practice_history(db, user_id: str, as_of: str) -> list[dict[str, Any]]:
    """Fetch strictly terminal practice attempts finished before as_of for features-v1."""
    rows = db.execute(
        """SELECT a.puzzle_id, a.status, a.label, a.hint_count, a.duration_ms, a.ended_at, a.source, s.mode
           FROM attempts a
           JOIN training_sessions s ON s.id = a.session_id
           WHERE s.user_id = ?
             AND s.mode = 'practice'
             AND a.status != 'active'
             AND a.ended_at IS NOT NULL
             AND a.ended_at < ?
           ORDER BY a.ended_at ASC, a.id ASC""",
        (user_id, as_of),
    ).fetchall()
    theme_rows = db.execute("SELECT puzzle_id, theme FROM puzzle_themes").fetchall()
    themes_map: dict[str, list[str]] = {}
    for tr in theme_rows:
        themes_map.setdefault(tr["puzzle_id"], []).append(tr["theme"])
    return [
        {
            "status": r["status"],
            "mode": r["mode"],
            "label": r["label"],
            "hint_count": int(r["hint_count"]),
            "duration_ms": r["duration_ms"],
            "ended_at": r["ended_at"],
            "source": r["source"],
            "themes": themes_map.get(r["puzzle_id"], []),
        }
        for r in rows
    ]


def _compute_fixed_pretest_rating(db, user_id: str, fallback_rating: float) -> float:
    """Derive fixed-group center rating strictly from assessment_pre attempts so control band stays constant."""
    rows = db.execute(
        """SELECT p.rating, a.label
           FROM attempts a
           JOIN training_sessions s ON s.id = a.session_id
           JOIN puzzles p ON p.id = a.puzzle_id
           WHERE s.user_id = ? AND s.mode = 'assessment_pre' AND a.status != 'active' AND a.label IS NOT NULL
           ORDER BY a.ended_at ASC, a.id ASC""",
        (user_id,),
    ).fetchall()
    if not rows:
        return fallback_rating
    rating = DEFAULT_RATING
    for row in rows:
        rating, _ = update_elo(rating, float(row["rating"]), int(row["label"]))
    return rating


@router.post("/api/v1/sessions/{session_id}/recommendations", status_code=201)
def create_recommendation(
    session_id: str,
    user: dict[str, Any] = Depends(_require_profile),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/v1/sessions/{session_id}/recommendations"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, user["id"], "POST", path, idempotency_key, {})
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        sess = _get_session_and_check_owner(db, session_id, user["id"])
        if sess["status"] != "active":
            raise ApiError(409, "ATTEMPT_TERMINAL", "Phiên luyện tập đã kết thúc.")

        active_row = db.execute(
            "SELECT * FROM attempts WHERE session_id = ? AND status = 'active' LIMIT 1",
            (session_id,),
        ).fetchone()
        if active_row:
            updated, timed_out, _ = _maybe_timeout_attempt(db, dict(active_row), user["id"], sess["mode"])
            if not timed_out and updated["status"] == "active":
                raise ApiError(409, "ACTIVE_ATTEMPT", "Vẫn còn một lượt đang mở trong phiên.")

        # Single UTC timestamp shared by recommendation.created_at and attempt.started_at
        # (required by scripts/audit_dataset.py: features_as_of == started_at).
        now_ts = utc_now()
        mode = sess["mode"]

        prof_row = db.execute(
            "SELECT rating, theme_stats FROM learner_profiles WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
        learner_rating = float(prof_row["rating"]) if prof_row else DEFAULT_RATING
        theme_stats = json.loads(prof_row["theme_stats"]) if prof_row else default_theme_stats()

        model_version_id: str | None = None
        used_fallback = True
        feature_snapshot: dict[str, int | float]

        if mode in ("assessment_pre", "assessment_post"):
            pre_form = user.get("pretest_form") or "A"
            form_code = pre_form if mode == "assessment_pre" else ("B" if pre_form == "A" else "A")
            set_rows = db.execute(
                """SELECT a.position_order, a.primary_theme, p.id, p.dataset_version,
                          p.fen, p.solution_uci, p.rating, p.position_group, p.source_url
                   FROM assessment_sets a
                   JOIN puzzles p ON p.id = a.puzzle_id
                   WHERE a.form_code = ?
                   ORDER BY a.position_order ASC""",
                (form_code,),
            ).fetchall()
            ordered_puzzles = []
            for r in set_rows:
                full = _load_puzzle_full(db, r["id"])
                full["position_order"] = int(r["position_order"])
                ordered_puzzles.append(full)
            done_ids = {
                r[0]
                for r in db.execute(
                    "SELECT puzzle_id FROM attempts WHERE session_id = ?",
                    (session_id,),
                )
            }
            selection = select_assessment_puzzle(ordered_puzzles, done_ids, form_code=form_code)
            if selection is None:
                raise ApiError(409, "CATALOG_EXHAUSTED", f"Đã hoàn thành đủ 12 câu bộ đề kiểm tra {form_code}.")
            feature_snapshot = build_features([], selection.puzzle, FEATURE_SCHEMA_VERSION, as_of=now_ts)
        else:
            seen_groups = {
                r[0]
                for r in db.execute(
                    """SELECT DISTINCT p.position_group
                       FROM attempts a
                       JOIN training_sessions s ON s.id = a.session_id
                       JOIN puzzles p ON p.id = a.puzzle_id
                       WHERE s.user_id = ?""",
                    (user["id"],),
                )
            }
            reserved_ids = {r[0] for r in db.execute("SELECT puzzle_id FROM assessment_sets")}
            cooldown_cutoff = (
                (_parse_iso(now_ts) - timedelta(days=COOLDOWN_DAYS)).isoformat(timespec="microseconds").replace("+00:00", "Z")
            )
            recent_ids = {
                r[0]
                for r in db.execute(
                    """SELECT DISTINCT a.puzzle_id
                       FROM attempts a
                       JOIN training_sessions s ON s.id = a.session_id
                       WHERE s.user_id = ? AND a.started_at >= ?""",
                    (user["id"], cooldown_cutoff),
                )
            }
            all_candidates = _load_practice_candidates(db)
            candidates = filter_candidates(all_candidates, seen_groups, reserved_ids, recent_ids)
            if not candidates:
                raise ApiError(409, "CATALOG_EXHAUSTED", "Không còn bài tập phù hợp trong kho luyện.")

            history = _load_user_prior_practice_history(db, user["id"], now_ts)
            vectors = [
                build_features(history, c, FEATURE_SCHEMA_VERSION, as_of=now_ts, profile_theme_stats=theme_stats)
                for c in candidates
            ]
            handle, active_model_row, used_fallback = load_active_model_handle(db)
            has_model = handle is not None
            model_version_id = handle.model_version_id if handle is not None else None
            probs = predict_batch(vectors, handle, learner_rating=learner_rating)
            prob_map = {str(c["id"]): float(p) for c, p in zip(candidates, probs)}
            vector_map = {str(c["id"]): v for c, v in zip(candidates, vectors)}

            completed_in_session = db.execute(
                "SELECT COUNT(*) FROM attempts WHERE session_id = ?",
                (session_id,),
            ).fetchone()[0]
            seed = _deterministic_seed(session_id, int(completed_in_session))
            exp_group = user.get("experiment_group") or "personalized"
            fixed_band = None
            if exp_group == "fixed":
                fixed_center = _compute_fixed_pretest_rating(db, user["id"], learner_rating)
                fixed_band = fixed_rating_band(fixed_center)

            selection = select(
                candidates,
                {"rating": learner_rating, "theme_stats": theme_stats},
                prob_map,
                seed=seed,
                experiment_group=exp_group,
                has_model=has_model,
                fixed_band=fixed_band,
            )
            if selection is None:
                raise ApiError(409, "CATALOG_EXHAUSTED", "Không còn bài tập phù hợp trong kho luyện.")
            feature_snapshot = vector_map[str(selection.puzzle["id"])]

        rec_id = str(uuid4())
        attempt_id = str(uuid4())
        source_val = "real"
        consent_flag = int(bool(user.get("consent", 0)))

        rec_row = db.execute(
            """INSERT INTO recommendations
               (id, session_id, puzzle_id, model_version_id, policy_version,
                feature_schema_version, feature_snapshot, predicted_probability, reason, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING *""",
            (
                rec_id,
                session_id,
                selection.puzzle["id"],
                model_version_id,
                selection.policy_version,
                FEATURE_SCHEMA_VERSION,
                json.dumps(feature_snapshot),
                round(float(selection.predicted_probability), 6),
                selection.reason,
                now_ts,
            ),
        ).fetchone()
        attempt_row = db.execute(
            """INSERT INTO attempts
               (id, session_id, recommendation_id, puzzle_id, model_version_id, status,
                started_at, ended_at, duration_ms, hint_count, revision, current_fen,
                next_ply, label, source, consent_at_start)
               VALUES (?, ?, ?, ?, ?, 'active', ?, NULL, NULL, 0, 0, ?, 0, NULL, ?, ?) RETURNING *""",
            (
                attempt_id,
                session_id,
                rec_id,
                selection.puzzle["id"],
                model_version_id,
                now_ts,
                selection.puzzle["fen"],
                source_val,
                consent_flag,
            ),
        ).fetchone()

        attempt_pub = _public_attempt(dict(attempt_row))
        attempt_pub["remaining_seconds"] = DEADLINE_SECONDS
        result = {
            "recommendation": _public_recommendation(dict(rec_row)),
            "puzzle": public_puzzle(selection.puzzle, reveal_themes=False),
            "attempt": attempt_pub,
            "explanation": selection.explanation,
            "used_fallback": used_fallback,
        }
        _save_idempotency(db, user["id"], "POST", path, idempotency_key, rhash, 201, result)
        return result


@router.get("/api/v1/models/active")
def get_active_model(user: dict[str, Any] = Depends(_require_profile)):
    del user
    with transaction(write=False) as db:
        handle, row_dict, used_fallback = load_active_model_handle(db)
        if handle is None:
            return {"model": None, "fallback": True}
        return {"model": _public_model(row_dict), "fallback": bool(used_fallback)}


def _execute_training_run(run_id: str, snapshot_path: str, dataset_version: str, seed: int) -> None:
    try:
        with transaction(write=True) as db:
            db.execute("UPDATE training_runs SET status = 'running' WHERE id = ?", (run_id,))
            active_handle, active_row, _ = load_active_model_handle(db)
            active_train_count = 0
            if active_row and active_row.get("metrics"):
                m = json.loads(active_row["metrics"]) if isinstance(active_row["metrics"], str) else active_row["metrics"]
                active_train_count = int(m.get("train_count", 0))

        outcome = train(
            snapshot_path,
            {"dataset_version": dataset_version, "seed": seed},
            active_model_handle=active_handle,
            active_train_count=active_train_count,
        )
        completed_at = utc_now()
        with transaction(write=True) as db:
            if outcome["status"] == "accepted" and outcome["model_id"]:
                db.execute(
                    "UPDATE model_versions SET status = 'retired' WHERE status = 'active'"
                )
                db.execute(
                    """INSERT INTO model_versions
                       (id, training_run_id, feature_schema_version, dataset_version,
                        artifact_sha256, artifact_path, status, metrics, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)""",
                    (
                        outcome["model_id"],
                        run_id,
                        FEATURE_SCHEMA_VERSION,
                        dataset_version,
                        outcome["artifact_sha256"],
                        outcome["artifact_path"],
                        json.dumps(outcome["metrics"], ensure_ascii=False),
                        completed_at,
                    ),
                )
            db.execute(
                """UPDATE training_runs
                   SET status = ?, metrics = ?, reason = ?, completed_at = ?
                   WHERE id = ?""",
                (
                    outcome["status"],
                    json.dumps(outcome["metrics"], ensure_ascii=False) if outcome["metrics"] is not None else None,
                    outcome["reason"],
                    completed_at,
                    run_id,
                ),
            )
    except Exception as exc:
        with transaction(write=True) as db:
            db.execute(
                "UPDATE training_runs SET status = 'failed', reason = ?, completed_at = ? WHERE id = ?",
                (str(exc), utc_now(), run_id),
            )
    finally:
        if _TRAINING_LOCK.locked():
            _TRAINING_LOCK.release()


@router.post("/api/v1/admin/training-runs", status_code=202)
def start_training_run(
    body: TrainRequest,
    background_tasks: BackgroundTasks,
    principal: str = Depends(_require_admin),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = "/api/v1/admin/training-runs"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, principal, "POST", path, idempotency_key, body.model_dump())
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])

        cutoff_dt = _parse_iso(body.cutoff_at)
        if cutoff_dt > datetime.now(timezone.utc) + timedelta(seconds=5):
            raise ApiError(422, "VALIDATION_ERROR", "cutoff_at không được nằm ở tương lai.")

        snap = db.execute(
            "SELECT * FROM dataset_snapshots WHERE version = ?",
            (body.dataset_version,),
        ).fetchone()
        if not snap:
            raise ApiError(404, "NOT_FOUND", f"Không tìm thấy dataset_snapshot: {body.dataset_version}.")

        busy = db.execute(
            "SELECT id FROM training_runs WHERE status IN ('queued', 'running') LIMIT 1"
        ).fetchone()
        if busy or not _TRAINING_LOCK.acquire(blocking=False):
            raise ApiError(409, "TRAINING_BUSY", "Đang có một tác vụ huấn luyện chạy nền.")

        run_id = str(uuid4())
        now_ts = utc_now()
        try:
            row = db.execute(
                """INSERT INTO training_runs
                   (id, status, dataset_version, cutoff_at, seed, metrics, reason, created_at, completed_at)
                   VALUES (?, 'queued', ?, ?, ?, NULL, NULL, ?, NULL) RETURNING *""",
                (run_id, body.dataset_version, body.cutoff_at, body.seed, now_ts),
            ).fetchone()
            result = _public_run(dict(row))
            _save_idempotency(db, principal, "POST", path, idempotency_key, rhash, 202, result)
        except Exception:
            if _TRAINING_LOCK.locked():
                _TRAINING_LOCK.release()
            raise

    background_tasks.add_task(_execute_training_run, run_id, snap["path"], body.dataset_version, body.seed)
    return result


@router.get("/api/v1/admin/training-runs/{run_id}")
def get_training_run(run_id: str, _principal: str = Depends(_require_admin)):
    with transaction(write=False) as db:
        row = db.execute("SELECT * FROM training_runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            raise ApiError(404, "NOT_FOUND", "Không tìm thấy lần huấn luyện.")
        return _public_run(dict(row))


# --- Local host helper routes for Admin ML UI (outside contracts/v1.json v1.0.0) ---


@router.get("/api/admin/overview")
def admin_overview(_principal: str = Depends(_require_admin)):
    with transaction(write=False) as db:
        handle, active_row, used_fallback = load_active_model_handle(db)
        models = db.execute("SELECT * FROM model_versions ORDER BY created_at DESC").fetchall()
        runs = db.execute("SELECT * FROM training_runs ORDER BY created_at DESC LIMIT 20").fetchall()
        snaps = db.execute("SELECT version, cutoff_at, manifest_sha256, source_counts FROM dataset_snapshots ORDER BY cutoff_at DESC").fetchall()
        real_attempts = db.execute(
            """SELECT COUNT(*) FROM attempts a
               JOIN training_sessions s ON s.id = a.session_id
               WHERE a.source='real' AND a.consent_at_start=1 AND s.mode='practice' AND a.status!='active'"""
        ).fetchone()[0]
        synth_attempts = db.execute("SELECT COUNT(*) FROM attempts WHERE source='synthetic' AND status!='active'").fetchone()[0]
        return {
            "active_model": _public_model(active_row) if handle else None,
            "fallback": bool(used_fallback),
            "models": [_public_model(dict(m)) for m in models],
            "training_runs": [_public_run(dict(r)) for r in runs],
            "snapshots": [
                {
                    "version": s["version"],
                    "cutoff_at": s["cutoff_at"],
                    "manifest_sha256": s["manifest_sha256"],
                    "source_counts": json.loads(s["source_counts"]),
                }
                for s in snaps
            ],
            "attempt_counts": {"real_practice_terminal": int(real_attempts), "synthetic_terminal": int(synth_attempts)},
        }


@router.post("/api/admin/models/{model_id}/activate")
def admin_activate_model(
    model_id: str,
    principal: str = Depends(_require_admin),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    path = f"/api/admin/models/{model_id}/activate"
    with transaction(write=True) as db:
        rhash, replay = _check_idempotency(db, principal, "POST", path, idempotency_key, {"model_id": model_id})
        if replay is not None:
            return JSONResponse(status_code=replay[0], content=replay[1])
        try:
            if model_id == "rollback":
                updated = rollback_model(db)
            else:
                updated = activate_model_atomic(db, model_id)
        except ValueError as exc:
            raise ApiError(409, "VALIDATION_ERROR", str(exc))
        result = {"model": _public_model(updated), "fallback": False}
        _save_idempotency(db, principal, "POST", path, idempotency_key, rhash, 200, result)
        return result
