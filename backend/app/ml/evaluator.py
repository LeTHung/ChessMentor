"""Offline evaluation, 7-model benchmark comparison, cluster bootstrap CI, and Mann-Whitney U."""
from collections import defaultdict
from typing import Any, Callable, Mapping, Sequence

import numpy as np
from scipy.stats import mannwhitneyu
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .features import DEFAULT_RATING, FEATURE_NAMES, elo_probability
from .predictor import clamp_probability
from .trainer import (
    DEFAULT_C_GRID,
    accuracy_safe,
    brier_score,
    build_lr_pipeline,
    f1_safe,
    log_loss_clamped,
    records_to_xy,
    reliability_bins,
    roc_auc_safe,
)


def _metric_bundle(y_true: Sequence[int], p_pred: Sequence[float]) -> dict[str, Any]:
    y_list = [int(v) for v in y_true]
    p_list = [clamp_probability(float(v)) for v in p_pred]
    auc = roc_auc_safe(y_list, p_list)
    return {
        "n": len(y_list),
        "log_loss": round(log_loss_clamped(y_list, p_list), 6),
        "brier": round(brier_score(y_list, p_list), 6),
        "roc_auc": round(auc, 6) if auc is not None else None,
        "accuracy": round(accuracy_safe(y_list, p_list), 6),
        "f1": round(f1_safe(y_list, p_list), 6),
        "reliability_bins": reliability_bins(y_list, p_list, n_bins=5),
    }


def user_level_bootstrap_ci(
    records: Sequence[Mapping[str, Any]],
    p_pred: Sequence[float],
    metric_fn: Callable[[Sequence[int], Sequence[float]], float],
    *,
    n_boot: int = 500,
    seed: int = 42,
    alpha: float = 0.05,
) -> list[float] | None:
    """Estimate percentile CI by resampling entire user_id clusters with replacement."""
    if not records:
        return None
    clusters: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for rec, p in zip(records, p_pred):
        clusters[str(rec["user_id"])].append((int(rec["label"]), float(p)))
    users = list(clusters.keys())
    if len(users) < 2:
        return None

    rng = np.random.default_rng(seed)
    stats: list[float] = []
    for _ in range(n_boot):
        picked = rng.integers(0, len(users), size=len(users))
        ys: list[int] = []
        ps: list[float] = []
        for idx in picked:
            for y, p in clusters[users[int(idx)]]:
                ys.append(y)
                ps.append(p)
        if ys:
            stats.append(float(metric_fn(ys, ps)))
    if not stats:
        return None
    lo = float(np.quantile(stats, alpha / 2.0))
    hi = float(np.quantile(stats, 1.0 - alpha / 2.0))
    return [round(lo, 4), round(hi, 4)]


def _breakdown_by_slice(
    records: Sequence[Mapping[str, Any]],
    p_pred: Sequence[float],
) -> dict[str, Any]:
    by_theme: dict[str, list[tuple[int, float]]] = defaultdict(list)
    by_cold: dict[str, list[tuple[int, float]]] = defaultdict(list)
    by_user: dict[str, list[tuple[int, float]]] = defaultdict(list)

    for rec, p in zip(records, p_pred):
        feats = rec["features"]
        y = int(rec["label"])
        for t_key, t_name in (("theme_fork", "fork"), ("theme_pin", "pin"), ("theme_mate", "mate")):
            if int(feats.get(t_key, 0)) == 1:
                by_theme[t_name].append((y, float(p)))
        bucket = "cold_start_lt3" if int(feats.get("prior_count", 0)) < 3 else "experienced_ge3"
        by_cold[bucket].append((y, float(p)))
        by_user[str(rec["user_id"])].append((y, float(p)))

    def summarize(groups: Mapping[str, list[tuple[int, float]]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, pairs in sorted(groups.items()):
            ys = [a for a, _ in pairs]
            ps = [b for _, b in pairs]
            out[key] = {
                "n": len(ys),
                "log_loss": round(log_loss_clamped(ys, ps), 4),
                "brier": round(brier_score(ys, ps), 4),
            }
        return out

    return {
        "by_theme": summarize(by_theme),
        "by_cold_start": summarize(by_cold),
        "user_count": len(by_user),
    }


def evaluate(artifact: Any, records: Sequence[Mapping[str, Any]], *, seed: int = 42) -> dict[str, Any]:
    """Evaluate a fitted pipeline or ModelHandle on labeled records with cluster bootstrap CI."""
    pipeline = artifact.pipeline if hasattr(artifact, "pipeline") else artifact
    X, y = records_to_xy(records)
    probs = [clamp_probability(float(p)) for p in pipeline.predict_proba(X)[:, 1]]
    y_list = [int(v) for v in y]
    bundle = _metric_bundle(y_list, probs)
    bundle["log_loss_ci95"] = user_level_bootstrap_ci(records, probs, log_loss_clamped, seed=seed)
    bundle["brier_ci95"] = user_level_bootstrap_ci(records, probs, brier_score, seed=seed)
    bundle["breakdowns"] = _breakdown_by_slice(records, probs)
    return bundle


def _iqr(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    q75, q25 = np.percentile(values, [75, 25])
    return float(q75 - q25)


def mann_whitney_ab_test(
    personalized_deltas: Sequence[float],
    fixed_deltas: Sequence[float],
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Non-parametric A/B comparison of (posttest - pretest) deltas between personalized and fixed groups."""
    p_arr = [float(x) for x in personalized_deltas]
    f_arr = [float(x) for x in fixed_deltas]
    if not p_arr or not f_arr:
        raise ValueError("Both personalized and fixed groups must be non-empty.")

    u_res = mannwhitneyu(p_arr, f_arr, alternative="two-sided")
    rng = np.random.default_rng(seed)
    diffs: list[float] = []
    for _ in range(n_boot):
        sp = rng.choice(p_arr, size=len(p_arr), replace=True)
        sf = rng.choice(f_arr, size=len(f_arr), replace=True)
        diffs.append(float(np.mean(sp) - np.mean(sf)))
    ci_lo, ci_hi = np.quantile(diffs, [0.025, 0.975])

    return {
        "personalized": {
            "n": len(p_arr),
            "mean": round(float(np.mean(p_arr)), 4),
            "median": round(float(np.median(p_arr)), 4),
            "iqr": round(_iqr(p_arr), 4),
        },
        "fixed": {
            "n": len(f_arr),
            "mean": round(float(np.mean(f_arr)), 4),
            "median": round(float(np.median(f_arr)), 4),
            "iqr": round(_iqr(f_arr), 4),
        },
        "mean_diff_personalized_minus_fixed": round(float(np.mean(p_arr) - np.mean(f_arr)), 4),
        "diff_ci95": [round(float(ci_lo), 4), round(float(ci_hi), 4)],
        "mann_whitney_u": round(float(u_res.statistic), 4),
        "p_value": round(float(u_res.pvalue), 4),
        "significant_0_05": bool(u_res.pvalue < 0.05),
    }


def _select_best_lr(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    *,
    c_grid: Sequence[float] = DEFAULT_C_GRID,
    seed: int = 42,
) -> tuple[Pipeline, float, float]:
    best_pipe: Pipeline | None = None
    best_c = float(c_grid[0])
    best_ll = float("inf")
    for c_val in c_grid:
        pipe = build_lr_pipeline(float(c_val), seed=seed)
        pipe.fit(X_train, y_train)
        p_val = pipe.predict_proba(X_val)[:, 1]
        ll = log_loss_clamped([int(v) for v in y_val], [float(v) for v in p_val])
        if ll < best_ll:
            best_ll = ll
            best_c = float(c_val)
            best_pipe = pipe
    assert best_pipe is not None
    return best_pipe, best_c, best_ll


def compare_seven_models(
    train_records: Sequence[Mapping[str, Any]],
    val_records: Sequence[Mapping[str, Any]],
    test_records: Sequence[Mapping[str, Any]],
    *,
    seed: int = 42,
    v1_cap: int = 1000,
) -> dict[str, Any]:
    """Compare all 7 methods fairly on the same holdout test split and features-v1.

    Models:
      1. Prior Baseline
      2. Elo Baseline
      3. Naïve Bayes (GaussianNB)
      4. Decision Tree (max_depth=5)
      5. kNN (k=15)
      6. Logistic Regression V1 (first v1_cap train rows)
      7. Logistic Regression V2 (full train split)
    """
    X_train, y_train = records_to_xy(train_records)
    X_val, y_val = records_to_xy(val_records)
    X_test, y_test = records_to_xy(test_records)
    y_test_list = [int(v) for v in y_test]

    results: dict[str, Any] = {}

    # 1. Prior Baseline
    prior_rate = float(np.mean(y_train))
    p_prior = [clamp_probability(prior_rate)] * len(test_records)
    results["Prior Baseline"] = {
        **_metric_bundle(y_test_list, p_prior),
        "log_loss_ci95": user_level_bootstrap_ci(test_records, p_prior, log_loss_clamped, seed=seed),
        "brier_ci95": user_level_bootstrap_ci(test_records, p_prior, brier_score, seed=seed),
    }

    # 2. Elo Baseline (uses per-record learner_rating_before when available, else 1200)
    p_elo = [
        clamp_probability(
            elo_probability(
                float(r["features"]["puzzle_rating"]),
                float(r.get("learner_rating_before", DEFAULT_RATING)),
            )
        )
        for r in test_records
    ]
    results["Elo Baseline"] = {
        **_metric_bundle(y_test_list, p_elo),
        "log_loss_ci95": user_level_bootstrap_ci(test_records, p_elo, log_loss_clamped, seed=seed),
        "brier_ci95": user_level_bootstrap_ci(test_records, p_elo, brier_score, seed=seed),
    }

    # 3-5. Classic ML benchmarks with train-only StandardScaler
    classic_specs = {
        "Naïve Bayes (GaussianNB)": Pipeline([("scaler", StandardScaler()), ("clf", GaussianNB())]),
        "Decision Tree (max_depth=5)": Pipeline(
            [("scaler", StandardScaler()), ("clf", DecisionTreeClassifier(max_depth=5, random_state=seed))]
        ),
        "kNN (k=15)": Pipeline([("scaler", StandardScaler()), ("clf", KNeighborsClassifier(n_neighbors=15))]),
    }
    for name, pipe in classic_specs.items():
        pipe.fit(X_train, y_train)
        probs = [clamp_probability(float(p)) for p in pipe.predict_proba(X_test)[:, 1]]
        results[name] = {
            **_metric_bundle(y_test_list, probs),
            "log_loss_ci95": user_level_bootstrap_ci(test_records, probs, log_loss_clamped, seed=seed),
            "brier_ci95": user_level_bootstrap_ci(test_records, probs, brier_score, seed=seed),
        }

    # 6. Logistic Regression V1 (first v1_cap rows)
    v1_count = min(int(v1_cap), len(train_records))
    X_v1, y_v1 = X_train[:v1_count], y_train[:v1_count]
    pipe_v1, c_v1, val_ll_v1 = _select_best_lr(X_v1, y_v1, X_val, y_val, seed=seed)
    p_v1 = [clamp_probability(float(p)) for p in pipe_v1.predict_proba(X_test)[:, 1]]
    results[f"Logistic Regression V1 ({v1_count})"] = {
        **_metric_bundle(y_test_list, p_v1),
        "best_c": c_v1,
        "val_log_loss": round(val_ll_v1, 6),
        "log_loss_ci95": user_level_bootstrap_ci(test_records, p_v1, log_loss_clamped, seed=seed),
        "brier_ci95": user_level_bootstrap_ci(test_records, p_v1, brier_score, seed=seed),
    }

    # 7. Logistic Regression V2 (full train split)
    pipe_v2, c_v2, val_ll_v2 = _select_best_lr(X_train, y_train, X_val, y_val, seed=seed)
    p_v2 = [clamp_probability(float(p)) for p in pipe_v2.predict_proba(X_test)[:, 1]]
    clf_v2 = pipe_v2.named_steps["clf"]
    coeffs = {name: round(float(w), 6) for name, w in zip(FEATURE_NAMES, clf_v2.coef_[0])}
    results[f"Logistic Regression V2 ({len(train_records)})"] = {
        **_metric_bundle(y_test_list, p_v2),
        "best_c": c_v2,
        "val_log_loss": round(val_ll_v2, 6),
        "coefficients": coeffs,
        "intercept": round(float(clf_v2.intercept_[0]), 6),
        "log_loss_ci95": user_level_bootstrap_ci(test_records, p_v2, log_loss_clamped, seed=seed),
        "brier_ci95": user_level_bootstrap_ci(test_records, p_v2, brier_score, seed=seed),
        "breakdowns": _breakdown_by_slice(test_records, p_v2),
    }

    return {
        "n_train": len(train_records),
        "n_val": len(val_records),
        "n_test": len(test_records),
        "models": results,
        "v2_coefficients": coeffs,
    }
