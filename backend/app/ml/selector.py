"""Adaptive 80/20 policy selector (policy-v1) with fixed A/B control and assessment order."""
from dataclasses import dataclass
import random
from typing import Any, Mapping, Sequence, Set

from .features import DEFAULT_RATING, THEMES, theme_beta_mean

POLICY_VERSION = "policy-v1"
BASELINE_POLICY_VERSION = "baseline-v1"
TARGET_PROBABILITY = 0.65
WEAKNESS_PROBABILITY = 0.80
COOLDOWN_DAYS = 7

THEME_LABELS_VI = {
    "fork": "Đòn đôi (Fork)",
    "pin": "Ghim quân (Pin)",
    "mate": "Chiếu hết (Mate)",
}


@dataclass(frozen=True)
class Selection:
    puzzle: dict[str, Any]
    predicted_probability: float
    reason: str  # 'weakness' | 'explore' | 'assessment' | 'fallback'
    policy_version: str
    explanation: str


def fixed_rating_band(pretest_rating: float, half_width: float = 120.0) -> tuple[float, float]:
    """Difficulty band calibrated once from pretest for control group experiment_group='fixed'."""
    center = float(pretest_rating)
    return (center - float(half_width), center + float(half_width))


def filter_candidates(
    candidates: Sequence[Mapping[str, Any]],
    seen_position_groups: Set[str],
    reserved_puzzle_ids: Set[str],
    recent_puzzle_ids: Set[str],
) -> list[dict[str, Any]]:
    """Filter out assessment puzzles, already-seen position groups, and 7-day cooldown repeats."""
    eligible: list[dict[str, Any]] = []
    for item in candidates:
        pid = str(item["id"])
        group = str(item["position_group"])
        themes = [t for t in (item.get("themes") or []) if t in THEMES]
        if not themes:
            continue
        if pid in reserved_puzzle_ids or pid in recent_puzzle_ids or group in seen_position_groups:
            continue
        eligible.append(dict(item))
    return eligible


def _theme_rank_weakest(theme_stats: Mapping[str, Mapping[str, Any]] | None) -> list[str]:
    return sorted(THEMES, key=lambda t: (theme_beta_mean(theme_stats, t), t))


def _theme_rank_least_practiced(theme_stats: Mapping[str, Mapping[str, Any]] | None) -> list[str]:
    stats = theme_stats or {}
    return sorted(
        THEMES,
        key=lambda t: (int((stats.get(t) or {}).get("count", 0)), theme_beta_mean(stats, t), t),
    )


def select(
    candidates: Sequence[Mapping[str, Any]],
    profile: Mapping[str, Any],
    probabilities: Mapping[str, float] | Sequence[float],
    seed: int = 42,
    *,
    experiment_group: str = "personalized",
    has_model: bool = False,
    fixed_band: tuple[float, float] | None = None,
) -> Selection | None:
    """Select next practice puzzle deterministically given seed.

    - experiment_group='fixed': picks from fixed difficulty band around pretest rating,
      no 80/20 focus shift or adaptive probability targeting.
    - experiment_group='personalized': 80% weakest Beta theme ('weakness'),
      20% least-practiced theme ('explore'), then minimizes |p - 0.65| with puzzle_id tie-break.
    """
    if not candidates:
        return None

    if isinstance(probabilities, Mapping):
        prob_map = {str(k): float(v) for k, v in probabilities.items()}
    else:
        if len(probabilities) != len(candidates):
            raise ValueError("probabilities length must match candidates length.")
        prob_map = {str(c["id"]): float(p) for c, p in zip(candidates, probabilities)}

    learner_rating = float(profile.get("rating", DEFAULT_RATING))
    theme_stats = profile.get("theme_stats") or {}

    if experiment_group == "fixed":
        low, high = fixed_band if fixed_band is not None else fixed_rating_band(learner_rating)
        center = (low + high) / 2.0
        in_band = [dict(c) for c in candidates if low <= float(c["rating"]) <= high]
        pool = in_band if in_band else [dict(c) for c in candidates]
        chosen = min(pool, key=lambda c: (abs(float(c["rating"]) - center), str(c["id"])))
        p_val = prob_map[str(chosen["id"])]
        return Selection(
            puzzle=chosen,
            predicted_probability=p_val,
            reason="fallback",
            policy_version=BASELINE_POLICY_VERSION,
            explanation=(
                f"Nhóm đối chứng cố định (fixed): giữ dải độ khó {round(low)}–{round(high)} "
                f"theo điểm khởi điểm (xác suất ước lượng {round(p_val * 100)}%)."
            ),
        )

    rng = random.Random(seed)
    use_weakness = rng.random() < WEAKNESS_PROBABILITY
    ranked_themes = _theme_rank_weakest(theme_stats) if use_weakness else _theme_rank_least_practiced(theme_stats)
    base_reason = "weakness" if use_weakness else "explore"

    chosen_theme = ranked_themes[0]
    pool: list[dict[str, Any]] = []
    for theme in ranked_themes:
        matches = [dict(c) for c in candidates if theme in (c.get("themes") or [])]
        if matches:
            chosen_theme = theme
            pool = matches
            break
    if not pool:
        pool = [dict(c) for c in candidates]

    chosen = min(pool, key=lambda c: (abs(prob_map[str(c["id"])] - TARGET_PROBABILITY), str(c["id"])))
    p_val = prob_map[str(chosen["id"])]
    mastery_pct = round(theme_beta_mean(theme_stats, chosen_theme) * 100, 1)
    model_note = "Logistic Regression" if has_model else "Elo dự phòng"
    if use_weakness:
        explanation = (
            f"Ưu tiên chủ đề yếu (80%) — trọng tâm hiện tại đạt {mastery_pct}% / mục tiêu 70%. "
            f"Chọn bài gần vùng vừa sức 65% (ước lượng {round(p_val * 100)}% theo {model_note})."
        )
    else:
        explanation = (
            f"Nhánh khám phá (20%) — rèn kỹ năng ít luyện để phát hiện sớm chủ đề tụt điểm. "
            f"Ước lượng tự giải {round(p_val * 100)}% theo {model_note}."
        )

    return Selection(
        puzzle=chosen,
        predicted_probability=p_val,
        reason=base_reason,
        policy_version=POLICY_VERSION if has_model else BASELINE_POLICY_VERSION,
        explanation=explanation,
    )


def select_assessment_puzzle(
    ordered_assessment_puzzles: Sequence[Mapping[str, Any]],
    completed_puzzle_ids: Set[str],
    form_code: str = "A",
) -> Selection | None:
    """Return next fixed puzzle in Form A/B order (1..12) for assessment_pre/post."""
    ordered = sorted(ordered_assessment_puzzles, key=lambda r: int(r["position_order"]))
    for item in ordered:
        pid = str(item["id"])
        if pid not in completed_puzzle_ids:
            return Selection(
                puzzle=dict(item),
                predicted_probability=0.5,
                reason="assessment",
                policy_version="assessment-v1",
                explanation=f"Bài kiểm tra cố định Bộ {form_code} (câu {int(item['position_order'])}/12) — khóa gợi ý.",
            )
    return None
