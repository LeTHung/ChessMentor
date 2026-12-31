"""Model loader with SHA-256 verification and pure probability prediction."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import joblib
import numpy as np

from .features import DEFAULT_RATING, FEATURE_NAMES, FEATURE_SCHEMA_VERSION, elo_probability

PROB_EPS = 1e-6


@dataclass(frozen=True)
class ModelHandle:
    model_version_id: str
    pipeline: Any
    feature_names: tuple[str, ...]
    artifact_sha256: str
    dataset_version: str
    feature_schema_version: str


def clamp_probability(p: float, eps: float = PROB_EPS) -> float:
    return max(eps, min(1.0 - eps, float(p)))


def compute_file_sha256(path: Path | str) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_model_handle(model_row: Mapping[str, Any] | None) -> ModelHandle | None:
    """Verify artifact existence, SHA-256 integrity, and manifest schema before loading.

    Only loads trusted local artifacts referenced by model_versions; returns None
    safely on any mismatch or corruption so callers fall back to Elo baseline.
    """
    if not model_row:
        return None
    artifact_path = model_row.get("artifact_path")
    expected_sha = model_row.get("artifact_sha256")
    schema_version = model_row.get("feature_schema_version")
    if not artifact_path or not expected_sha or schema_version != FEATURE_SCHEMA_VERSION:
        return None

    joblib_path = Path(artifact_path)
    if not joblib_path.is_file():
        return None

    try:
        actual_sha = compute_file_sha256(joblib_path)
        if actual_sha != expected_sha:
            return None
        manifest_path = joblib_path.parent / "manifest.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
                return None
            manifest_features = tuple(manifest.get("feature_names") or ())
            if manifest_features and manifest_features != FEATURE_NAMES:
                return None
            if manifest.get("artifact_sha256") and manifest["artifact_sha256"] != actual_sha:
                return None
        pipeline = joblib.load(joblib_path)
        if not hasattr(pipeline, "predict_proba"):
            return None
        return ModelHandle(
            model_version_id=str(model_row["id"]),
            pipeline=pipeline,
            feature_names=FEATURE_NAMES,
            artifact_sha256=actual_sha,
            dataset_version=str(model_row.get("dataset_version", "")),
            feature_schema_version=str(schema_version),
        )
    except Exception:
        return None


def load_active_model_handle(db) -> tuple[ModelHandle | None, dict[str, Any] | None, bool]:
    """Return (handle, model_row, used_fallback) for the single active model in SQLite."""
    row = db.execute(
        "SELECT * FROM model_versions WHERE status = 'active' ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    if row is None:
        return None, None, True
    row_dict = dict(row)
    handle = load_model_handle(row_dict)
    if handle is None:
        return None, row_dict, True
    return handle, row_dict, False


def _vector_to_array(vector: Mapping[str, Any], feature_names: tuple[str, ...]) -> np.ndarray:
    return np.array([[float(vector[name]) for name in feature_names]], dtype=float)


def predict(
    vector: Mapping[str, Any],
    model_handle: ModelHandle | None = None,
    *,
    learner_rating: float = DEFAULT_RATING,
) -> float:
    """Predict P(solved_no_hint | vector) clamped to [1e-6, 1 - 1e-6].

    Does not access the database or global state. Uses Elo baseline when model_handle is None.
    """
    if model_handle is None:
        return clamp_probability(elo_probability(float(vector["puzzle_rating"]), float(learner_rating)))
    x = _vector_to_array(vector, model_handle.feature_names)
    proba = float(model_handle.pipeline.predict_proba(x)[0][1])
    return clamp_probability(proba)


def predict_batch(
    vectors: Sequence[Mapping[str, Any]],
    model_handle: ModelHandle | None = None,
    *,
    learner_rating: float = DEFAULT_RATING,
) -> list[float]:
    if not vectors:
        return []
    if model_handle is None:
        return [
            clamp_probability(elo_probability(float(v["puzzle_rating"]), float(learner_rating)))
            for v in vectors
        ]
    x = np.array(
        [[float(v[name]) for name in model_handle.feature_names] for v in vectors],
        dtype=float,
    )
    probs = model_handle.pipeline.predict_proba(x)[:, 1]
    return [clamp_probability(float(p)) for p in probs]
