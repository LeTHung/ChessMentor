"""Model trainer (StandardScaler + LogisticRegression L2), Validation Gate, artifact manifest & rollback."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any, Mapping, Sequence
from uuid import uuid4

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ..storage import APP_DIR, utc_now
from .features import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
from .predictor import (
    ModelHandle,
    clamp_probability,
    compute_file_sha256,
    load_model_handle,
)
from .selector import POLICY_VERSION

DEFAULT_C_GRID: tuple[float, ...] = (0.1, 1.0, 10.0)
MIN_NEW_REAL_SAMPLES = 100
MIN_TRAIN_SAMPLES = 1000
MIN_VAL_SAMPLES = 100
MIN_VAL_PER_CLASS = 20
GATE_MAX_LOGLOSS_DELTA = -0.005
GATE_MAX_BRIER_DELTA = 0.005
MIN_RETAINED_VERSIONS = 2

DEFAULT_ARTIFACTS_DIR = APP_DIR.parents[1] / "artifacts"


def log_loss_clamped(y_true: Sequence[int], p_pred: Sequence[float]) -> float:
    if not y_true:
        raise ValueError("y_true must not be empty.")
    total = 0.0
    for y, p in zip(y_true, p_pred):
        pc = clamp_probability(float(p))
        yi = int(y)
        total -= yi * float(np.log(pc)) + (1 - yi) * float(np.log(1.0 - pc))
    return total / len(y_true)


def brier_score(y_true: Sequence[int], p_pred: Sequence[float]) -> float:
    if not y_true:
        raise ValueError("y_true must not be empty.")
    return float(np.mean([(float(p) - int(y)) ** 2 for y, p in zip(y_true, p_pred)]))


def roc_auc_safe(y_true: Sequence[int], p_pred: Sequence[float]) -> float | None:
    if len(set(int(y) for y in y_true)) < 2:
        return None
    return float(roc_auc_score(y_true, p_pred))


def accuracy_safe(y_true: Sequence[int], p_pred: Sequence[float], threshold: float = 0.5) -> float:
    preds = [1 if float(p) >= threshold else 0 for p in p_pred]
    return float(accuracy_score(y_true, preds))


def f1_safe(y_true: Sequence[int], p_pred: Sequence[float], threshold: float = 0.5) -> float:
    preds = [1 if float(p) >= threshold else 0 for p in p_pred]
    return float(f1_score(y_true, preds, zero_division=0))


def reliability_bins(
    y_true: Sequence[int],
    p_pred: Sequence[float],
    n_bins: int = 5,
) -> list[dict[str, Any]]:
    """Return fixed-width probability calibration bins with sample counts."""
    bins: list[dict[str, Any]] = []
    for i in range(n_bins):
        low = i / n_bins
        high = (i + 1) / n_bins
        if i == n_bins - 1:
            pairs = [(int(y), float(p)) for y, p in zip(y_true, p_pred) if low <= float(p) <= high]
        else:
            pairs = [(int(y), float(p)) for y, p in zip(y_true, p_pred) if low <= float(p) < high]
        count = len(pairs)
        bins.append(
            {
                "bin": f"{low:.1f}-{high:.1f}",
                "low": round(low, 2),
                "high": round(high, 2),
                "count": count,
                "mean_predicted": round(sum(p for _, p in pairs) / count, 4) if count else None,
                "mean_actual": round(sum(y for y, _ in pairs) / count, 4) if count else None,
            }
        )
    return bins


def _code_commit_short() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=APP_DIR.parents[1],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or "unknown"
    except Exception:
        return "unknown"


def load_snapshot_records(snapshot_path: Path | str, *, allow_synthetic: bool = False) -> list[dict[str, Any]]:
    path = Path(snapshot_path)
    if not path.is_file():
        raise FileNotFoundError(f"Snapshot file not found: {path}")
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, 1):
            line = raw.strip()
            if not line:
                continue
            row = json.loads(line)
            if not allow_synthetic and row.get("source") != "real":
                raise ValueError(f"Line {line_no}: non-real record rejected (source={row.get('source')}).")
            if not allow_synthetic and row.get("consent") is not True:
                raise ValueError(f"Line {line_no}: record without consent=true rejected.")
            if row.get("status") == "active" or row.get("label") not in (0, 1):
                raise ValueError(f"Line {line_no}: record is not terminal or has invalid label.")
            feats = row.get("features") or {}
            if set(feats.keys()) != set(FEATURE_NAMES):
                raise ValueError(f"Line {line_no}: feature schema mismatch against features-v1.")
            records.append(row)
    return records


def records_to_xy(records: Sequence[Mapping[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
    X = np.array(
        [[float(r["features"][name]) for name in FEATURE_NAMES] for r in records],
        dtype=float,
    )
    y = np.array([int(r["label"]) for r in records], dtype=int)
    return X, y


def _split_counts(records: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    pos = sum(1 for r in records if int(r["label"]) == 1)
    neg = len(records) - pos
    return {"total": len(records), "pos": pos, "neg": neg}


def _evaluate_predictions(y: np.ndarray, p: Sequence[float]) -> dict[str, Any]:
    y_list = [int(v) for v in y]
    p_list = [clamp_probability(float(v)) for v in p]
    auc = roc_auc_safe(y_list, p_list)
    return {
        "log_loss": round(log_loss_clamped(y_list, p_list), 6),
        "brier": round(brier_score(y_list, p_list), 6),
        "roc_auc": round(auc, 6) if auc is not None else None,
        "accuracy": round(accuracy_safe(y_list, p_list), 6),
        "f1": round(f1_safe(y_list, p_list), 6),
        "reliability_bins": reliability_bins(y_list, p_list, n_bins=5),
    }


def build_lr_pipeline(c_value: float, seed: int = 42) -> Pipeline:
    return Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=float(c_value), class_weight=None, random_state=int(seed), max_iter=1000)),
        ]
    )


def train(
    snapshot_path: Path | str,
    config: Mapping[str, Any] | None = None,
    *,
    active_model_handle: ModelHandle | None = None,
    active_train_count: int = 0,
    artifacts_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Train Logistic Regression L2 candidate and apply the Validation Gate.

    Config keys (optional overrides for unit/pilot runs):
      - dataset_version (str)
      - seed (int, default 42)
      - c_grid (sequence[float], default (0.1, 1.0, 10.0))
      - allow_synthetic (bool, default False)
      - min_train_samples (int, default 1000)
      - min_new_samples (int, default 100)
      - min_val_samples (int, default 100)
      - min_val_per_class (int, default 20)
      - max_train_rows (int | None, optional cap for V1 slice training)
      - model_id (str | None)
    """
    cfg = dict(config or {})
    seed = int(cfg.get("seed", 42))
    c_grid = tuple(float(c) for c in cfg.get("c_grid", DEFAULT_C_GRID))
    allow_synthetic = bool(cfg.get("allow_synthetic", False))
    min_train = int(cfg.get("min_train_samples", MIN_TRAIN_SAMPLES))
    min_new = int(cfg.get("min_new_samples", MIN_NEW_REAL_SAMPLES))
    min_val = int(cfg.get("min_val_samples", MIN_VAL_SAMPLES))
    min_val_per_class = int(cfg.get("min_val_per_class", MIN_VAL_PER_CLASS))
    max_train_rows = cfg.get("max_train_rows")
    dataset_version = str(cfg.get("dataset_version", Path(snapshot_path).parent.name or "snapshot"))
    out_root = Path(artifacts_dir) if artifacts_dir is not None else DEFAULT_ARTIFACTS_DIR

    try:
        records = load_snapshot_records(snapshot_path, allow_synthetic=allow_synthetic)
    except Exception as exc:
        return {
            "status": "rejected",
            "reason": f"Snapshot không hợp lệ: {exc}",
            "counts": {},
            "metrics": None,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }

    train_recs = [r for r in records if r.get("split") == "train"]
    val_recs = [r for r in records if r.get("split") == "validation"]
    test_recs = [r for r in records if r.get("split") == "test"]
    if max_train_rows is not None:
        train_recs = train_recs[: int(max_train_rows)]

    train_counts = _split_counts(train_recs)
    val_counts = _split_counts(val_recs)
    test_counts = _split_counts(test_recs)
    counts = {"train": train_counts, "validation": val_counts, "test": test_counts}

    new_samples = max(0, train_counts["total"] - int(active_train_count))
    if active_model_handle is not None and new_samples < min_new:
        return {
            "status": "rejected",
            "reason": f"Chưa đủ mẫu mới kể từ phiên bản active ({new_samples} < {min_new}).",
            "counts": counts,
            "metrics": None,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }
    if train_counts["total"] < min_train:
        return {
            "status": "rejected",
            "reason": f"Tập train không đủ ngưỡng tối thiểu ({train_counts['total']} < {min_train}).",
            "counts": counts,
            "metrics": None,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }
    if train_counts["pos"] == 0 or train_counts["neg"] == 0:
        return {
            "status": "rejected",
            "reason": "Tập train phải có đủ cả 2 lớp nhãn (0 và 1).",
            "counts": counts,
            "metrics": None,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }
    if val_counts["total"] < min_val or val_counts["pos"] < min_val_per_class or val_counts["neg"] < min_val_per_class:
        return {
            "status": "rejected",
            "reason": (
                f"Tập validation chưa đạt ngưỡng ({val_counts['total']} mẫu, "
                f"pos={val_counts['pos']}, neg={val_counts['neg']}; yêu cầu >= {min_val} và >= {min_val_per_class}/lớp)."
            ),
            "counts": counts,
            "metrics": None,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }

    X_train, y_train = records_to_xy(train_recs)
    X_val, y_val = records_to_xy(val_recs)

    best_c: float | None = None
    best_pipe: Pipeline | None = None
    best_val_metrics: dict[str, Any] | None = None
    grid_results: list[dict[str, Any]] = []
    for c_val in c_grid:
        pipe = build_lr_pipeline(c_val, seed=seed)
        pipe.fit(X_train, y_train)
        val_probs = pipe.predict_proba(X_val)[:, 1]
        m = _evaluate_predictions(y_val, val_probs)
        grid_results.append({"C": c_val, "val_log_loss": m["log_loss"], "val_brier": m["brier"], "val_auc": m["roc_auc"]})
        if best_val_metrics is None or m["log_loss"] < best_val_metrics["log_loss"]:
            best_c = c_val
            best_pipe = pipe
            best_val_metrics = m

    assert best_pipe is not None and best_val_metrics is not None and best_c is not None

    gate_info: dict[str, Any] = {
        "has_active_model": active_model_handle is not None,
        "min_logloss_delta": GATE_MAX_LOGLOSS_DELTA,
        "max_brier_delta": GATE_MAX_BRIER_DELTA,
        "new_samples": new_samples,
    }
    accepted = True
    reject_reason: str | None = None
    if active_model_handle is not None:
        active_val_probs = active_model_handle.pipeline.predict_proba(X_val)[:, 1]
        active_val_metrics = _evaluate_predictions(y_val, active_val_probs)
        delta_ll = round(best_val_metrics["log_loss"] - active_val_metrics["log_loss"], 6)
        delta_brier = round(best_val_metrics["brier"] - active_val_metrics["brier"], 6)
        gate_info.update(
            {
                "active_model_version_id": active_model_handle.model_version_id,
                "active_val_log_loss": active_val_metrics["log_loss"],
                "active_val_brier": active_val_metrics["brier"],
                "delta_log_loss": delta_ll,
                "delta_brier": delta_brier,
            }
        )
        if delta_ll > GATE_MAX_LOGLOSS_DELTA or delta_brier > GATE_MAX_BRIER_DELTA:
            accepted = False
            reject_reason = (
                f"Không vượt Validation Gate: ΔLogLoss={delta_ll:+.4f} (cần ≤ {GATE_MAX_LOGLOSS_DELTA}), "
                f"ΔBrier={delta_brier:+.4f} (cần ≤ +{GATE_MAX_BRIER_DELTA})."
            )
    else:
        gate_info.update({"delta_log_loss": None, "delta_brier": None, "note": "Khởi tạo mô hình active đầu tiên."})

    scaler: StandardScaler = best_pipe.named_steps["scaler"]
    clf: LogisticRegression = best_pipe.named_steps["clf"]
    coefficients = {name: round(float(w), 6) for name, w in zip(FEATURE_NAMES, clf.coef_[0])}
    metrics = {
        "best_c": best_c,
        "grid_search": grid_results,
        "validation": best_val_metrics,
        "gate": gate_info,
        "counts": counts,
        "train_count": train_counts["total"],
        "source_mode": "synthetic" if allow_synthetic else "real",
        "coefficients": coefficients,
        "intercept": round(float(clf.intercept_[0]), 6),
    }

    if not accepted:
        return {
            "status": "rejected",
            "reason": reject_reason,
            "counts": counts,
            "metrics": metrics,
            "model_id": None,
            "artifact_path": None,
            "artifact_sha256": None,
            "manifest": None,
        }

    model_id = str(cfg.get("model_id") or uuid4())
    model_dir = out_root / model_id
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib_path = model_dir / "pipeline.joblib"
    joblib.dump(best_pipe, joblib_path)
    sha256 = compute_file_sha256(joblib_path)
    snapshot_sha256 = compute_file_sha256(snapshot_path)

    manifest = {
        "model_id": model_id,
        "dataset_version": dataset_version,
        "snapshot_sha256": snapshot_sha256,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "feature_names": list(FEATURE_NAMES),
        "policy_version": POLICY_VERSION,
        "artifact_sha256": sha256,
        "seed": seed,
        "code_hash": _code_commit_short(),
        "best_c": best_c,
        "class_weight": None,
        "source_mode": "synthetic" if allow_synthetic else "real",
        "counts": counts,
        "train_count": train_counts["total"],
        "scaler_mean": [round(float(v), 6) for v in scaler.mean_],
        "scaler_scale": [round(float(v), 6) for v in scaler.scale_],
        "coefficients": coefficients,
        "intercept": round(float(clf.intercept_[0]), 6),
        "metrics": metrics,
        "created_at": utc_now(),
    }
    (model_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "status": "accepted",
        "reason": "Đạt cổng kiểm duyệt Validation Gate.",
        "counts": counts,
        "metrics": metrics,
        "model_id": model_id,
        "artifact_path": str(joblib_path.resolve()),
        "artifact_sha256": sha256,
        "manifest": manifest,
    }


def activate_model_atomic(db, model_version_id: str) -> dict[str, Any]:
    """Atomically verify SHA-256 and switch the single active model pointer in SQLite."""
    row = db.execute("SELECT * FROM model_versions WHERE id = ?", (model_version_id,)).fetchone()
    if not row:
        raise ValueError(f"Model version not found: {model_version_id}")
    row_dict = dict(row)
    handle = load_model_handle(row_dict)
    if handle is None:
        raise ValueError("Tệp mô hình không tồn tại, sai định dạng hoặc sai mã kiểm tra SHA-256.")

    db.execute("UPDATE model_versions SET status = 'retired' WHERE status = 'active' AND id != ?", (model_version_id,))
    updated = db.execute(
        "UPDATE model_versions SET status = 'active' WHERE id = ? RETURNING *",
        (model_version_id,),
    ).fetchone()
    return dict(updated)


def rollback_model(db, target_model_id: str | None = None) -> dict[str, Any]:
    """Rollback active model pointer to an explicit valid version or the latest retired valid version."""
    if target_model_id:
        return activate_model_atomic(db, target_model_id)
    candidates = db.execute(
        "SELECT * FROM model_versions WHERE status = 'retired' ORDER BY created_at DESC"
    ).fetchall()
    for row in candidates:
        row_dict = dict(row)
        if load_model_handle(row_dict) is not None:
            return activate_model_atomic(db, row_dict["id"])
    raise ValueError("Không tìm thấy phiên bản hợp lệ trước đó để khôi phục (rollback).")
