"""Shared feature builder (features-v1) and profile statistics helpers (Beta & Elo).

Used identically by online recommendation inference and offline training/audit.
Never reads from DB or global state inside build_features().
"""
from datetime import datetime
import json
import math
from statistics import median
from typing import Any, Mapping, Sequence

from ..storage import utc_now

FEATURE_SCHEMA_VERSION = "features-v1"
THEMES: tuple[str, ...] = ("fork", "pin", "mate")
FEATURE_NAMES: tuple[str, ...] = (
    "puzzle_rating",
    "solution_plies",
    "theme_fork",
    "theme_pin",
    "theme_mate",
    "prior_count",
    "prior_no_hint_rate",
    "prior_mean_hints",
    "prior_median_duration_ms",
    "theme_mastery",
)
DEFAULT_RATING = 1200.0
ELO_K = 16.0
DEFAULT_MEDIAN_DURATION_MS = 60000.0


def _parse_iso(ts: str) -> datetime:
    if not isinstance(ts, str) or not ts:
        raise ValueError("Timestamp must be a non-empty ISO8601 string.")
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone information.")
    return dt


def default_theme_stats() -> dict[str, dict[str, float | int]]:
    return {t: {"alpha": 1.0, "beta": 1.0, "count": 0} for t in THEMES}


def theme_beta_mean(theme_stats: Mapping[str, Mapping[str, Any]] | None, theme: str) -> float:
    entry = (theme_stats or {}).get(theme) or {}
    alpha = float(entry.get("alpha", 1.0))
    beta = float(entry.get("beta", 1.0))
    total = alpha + beta
    return (alpha / total) if total > 0 else 0.5


def elo_probability(puzzle_rating: float, learner_rating: float) -> float:
    """Expected self-solve probability from rating gap: 1 / (1 + 10^((D - R) / 400))."""
    exponent = max(-60.0, min(60.0, (float(puzzle_rating) - float(learner_rating)) / 400.0))
    return 1.0 / (1.0 + (10.0 ** exponent))


def update_elo(
    learner_rating: float,
    puzzle_rating: float,
    label: int,
    k: float = ELO_K,
) -> tuple[float, float]:
    """Return (new_rating, delta) using Elo update R_new = R_old + K * (y - p)."""
    p = elo_probability(puzzle_rating, learner_rating)
    delta = float(k) * (int(label) - p)
    return float(learner_rating) + delta, delta


def update_theme_stats(
    theme_stats: Mapping[str, Mapping[str, Any]] | None,
    themes: Sequence[str],
    label: int,
) -> dict[str, dict[str, float | int]]:
    """Return a new theme_stats dict with Beta(alpha+=y, beta+=1-y, count+=1) applied."""
    updated: dict[str, dict[str, float | int]] = {}
    base = theme_stats or {}
    for t in THEMES:
        entry = base.get(t) or {}
        updated[t] = {
            "alpha": float(entry.get("alpha", 1.0)),
            "beta": float(entry.get("beta", 1.0)),
            "count": int(entry.get("count", 0)),
        }
    y = 1 if int(label) == 1 else 0
    for theme in set(themes):
        if theme in updated:
            updated[theme]["alpha"] = float(updated[theme]["alpha"]) + y
            updated[theme]["beta"] = float(updated[theme]["beta"]) + (1 - y)
            updated[theme]["count"] = int(updated[theme]["count"]) + 1
    return updated


def _extract_solution_plies(puzzle: Mapping[str, Any]) -> int:
    if "solution_plies" in puzzle and puzzle["solution_plies"] is not None:
        plies = int(puzzle["solution_plies"])
    else:
        sol = puzzle.get("solution_uci")
        if isinstance(sol, str):
            sol = json.loads(sol)
        if not isinstance(sol, Sequence) or isinstance(sol, (str, bytes)):
            raise ValueError("Puzzle must include non-empty solution_uci or solution_plies >= 1.")
        plies = len(sol)
    if plies < 1:
        raise ValueError("Puzzle solution_plies must be >= 1.")
    return plies


def _extract_themes(item: Mapping[str, Any]) -> list[str]:
    raw = item.get("themes")
    if isinstance(raw, str):
        raw = json.loads(raw)
    if not raw:
        return []
    return sorted({t for t in raw if t in THEMES})


def _filter_prior_history(
    history_before: Sequence[Mapping[str, Any]],
    as_of: str | None = None,
    real_only: bool = False,
) -> list[Mapping[str, Any]]:
    """Keep strictly terminal practice attempts finished before as_of.

    Assessment attempts (assessment_pre / assessment_post) are excluded so
    forced no-hint exam rules do not bias prior_mean_hints or practice priors.
    """
    cutoff_dt = _parse_iso(as_of) if as_of is not None else None
    valid: list[Mapping[str, Any]] = []
    for row in history_before:
        status = row.get("status")
        if status is None or status == "active":
            continue
        mode = row.get("mode")
        if mode is not None and mode != "practice":
            continue
        if real_only and row.get("source") != "real":
            continue
        ended_at = row.get("ended_at")
        if not ended_at:
            continue
        if cutoff_dt is not None and _parse_iso(ended_at) >= cutoff_dt:
            continue
        valid.append(row)
    return valid


def _beta_stats_from_history(
    valid_history: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, float | int]]:
    stats = default_theme_stats()
    for row in valid_history:
        themes = _extract_themes(row)
        label = int(row["label"]) if row.get("label") is not None else int(row.get("status") == "solved_no_hint")
        stats = update_theme_stats(stats, themes, label)
    return stats


def build_features(
    history_before: Sequence[Mapping[str, Any]],
    puzzle: Mapping[str, Any],
    feature_schema_version: str = FEATURE_SCHEMA_VERSION,
    *,
    as_of: str | None = None,
    profile_theme_stats: Mapping[str, Mapping[str, Any]] | None = None,
    real_only: bool = False,
) -> dict[str, int | float]:
    """Compute canonical 10-feature vector (features-v1) strictly prior to started_at.

    Intentionally excludes user_id and learner_rating for cold-start generalization
    and fair comparison against the Elo baseline.
    """
    if feature_schema_version != FEATURE_SCHEMA_VERSION:
        raise ValueError(f"Unsupported feature schema version: {feature_schema_version}")

    rating_raw = puzzle.get("rating")
    if rating_raw is None or not math.isfinite(float(rating_raw)):
        raise ValueError("Puzzle rating is missing or non-finite.")
    puzzle_rating = float(rating_raw)
    solution_plies = _extract_solution_plies(puzzle)
    puzzle_themes = _extract_themes(puzzle)
    if not puzzle_themes:
        raise ValueError("Puzzle must belong to at least one theme in ('fork', 'pin', 'mate').")

    valid_history = _filter_prior_history(history_before, as_of=as_of, real_only=real_only)
    prior_count = len(valid_history)
    if prior_count == 0:
        prior_no_hint_rate = 0.5
        prior_mean_hints = 0.0
        prior_median_duration_ms = DEFAULT_MEDIAN_DURATION_MS
    else:
        successes = sum(
            1
            for r in valid_history
            if (int(r["label"]) if r.get("label") is not None else int(r.get("status") == "solved_no_hint")) == 1
        )
        prior_no_hint_rate = (successes + 1.0) / (prior_count + 2.0)
        hints = [max(0, int(r.get("hint_count", 0))) for r in valid_history]
        prior_mean_hints = sum(hints) / prior_count
        durations = [max(0.0, float(r["duration_ms"])) for r in valid_history if r.get("duration_ms") is not None]
        prior_median_duration_ms = float(median(durations)) if durations else DEFAULT_MEDIAN_DURATION_MS

    stats_for_mastery = (
        profile_theme_stats if profile_theme_stats is not None else _beta_stats_from_history(valid_history)
    )
    theme_mastery = sum(theme_beta_mean(stats_for_mastery, t) for t in puzzle_themes) / len(puzzle_themes)

    vector: dict[str, int | float] = {
        "puzzle_rating": puzzle_rating,
        "solution_plies": solution_plies,
        "theme_fork": 1 if "fork" in puzzle_themes else 0,
        "theme_pin": 1 if "pin" in puzzle_themes else 0,
        "theme_mate": 1 if "mate" in puzzle_themes else 0,
        "prior_count": prior_count,
        "prior_no_hint_rate": round(prior_no_hint_rate, 6),
        "prior_mean_hints": round(prior_mean_hints, 6),
        "prior_median_duration_ms": round(prior_median_duration_ms, 3),
        "theme_mastery": round(theme_mastery, 6),
    }
    return {name: vector[name] for name in FEATURE_NAMES}


def verify_feature_snapshot_replay(
    history_before: Sequence[Mapping[str, Any]],
    puzzle: Mapping[str, Any],
    stored_snapshot: Mapping[str, Any],
    *,
    as_of: str,
    profile_theme_stats: Mapping[str, Mapping[str, Any]] | None = None,
    real_only: bool = False,
    tol: float = 1e-5,
) -> dict[str, Any]:
    """Rebuild features-v1 at as_of and verify exact agreement with frozen recommendation snapshot."""
    rebuilt = build_features(
        history_before,
        puzzle,
        FEATURE_SCHEMA_VERSION,
        as_of=as_of,
        profile_theme_stats=profile_theme_stats,
        real_only=real_only,
    )
    mismatches: dict[str, dict[str, Any]] = {}
    if set(stored_snapshot.keys()) != set(FEATURE_NAMES):
        return {
            "passed": False,
            "schema_mismatch": True,
            "missing": sorted(set(FEATURE_NAMES) - set(stored_snapshot.keys())),
            "extra": sorted(set(stored_snapshot.keys()) - set(FEATURE_NAMES)),
            "mismatches": mismatches,
            "rebuilt": rebuilt,
        }
    for name in FEATURE_NAMES:
        expected = float(rebuilt[name])
        actual = float(stored_snapshot[name])
        if not math.isclose(expected, actual, rel_tol=tol, abs_tol=tol):
            mismatches[name] = {"rebuilt": rebuilt[name], "stored": stored_snapshot[name]}
    return {
        "passed": len(mismatches) == 0,
        "schema_mismatch": False,
        "mismatches": mismatches,
        "rebuilt": rebuilt,
    }


def apply_attempt_to_profile(
    db,
    attempt_row: Mapping[str, Any],
    user_id: str,
    mode: str,
    label: int,
) -> dict[str, Any] | None:
    """Atomic finalizer hook for backend/app/attempts.py.

    Updates learner_profiles.rating (Elo K=16) and theme_stats (Beta) on both
    practice and assessment_pre (calibration), leaving assessment_post isolated.
    """
    if mode == "assessment_post":
        return None

    puzzle_row = db.execute("SELECT rating FROM puzzles WHERE id = ?", (attempt_row["puzzle_id"],)).fetchone()
    if not puzzle_row:
        return None
    puzzle_rating = float(puzzle_row["rating"])
    themes = [
        r["theme"]
        for r in db.execute("SELECT theme FROM puzzle_themes WHERE puzzle_id = ?", (attempt_row["puzzle_id"],)).fetchall()
    ]
    prof_row = db.execute(
        "SELECT rating, theme_stats FROM learner_profiles WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if prof_row:
        current_rating = float(prof_row["rating"])
        current_stats = json.loads(prof_row["theme_stats"])
    else:
        current_rating = DEFAULT_RATING
        current_stats = default_theme_stats()

    new_rating, delta = update_elo(current_rating, puzzle_rating, label, k=ELO_K)
    new_stats = update_theme_stats(current_stats, themes, label)
    now_iso = utc_now()
    db.execute(
        """INSERT INTO learner_profiles (user_id, rating, theme_stats, updated_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET
               rating = excluded.rating,
               theme_stats = excluded.theme_stats,
               updated_at = excluded.updated_at""",
        (user_id, round(new_rating, 4), json.dumps(new_stats), now_iso),
    )
    return {
        "rating_delta": round(delta, 2),
        "rating_after": round(new_rating, 2),
        "theme_stats": new_stats,
    }
