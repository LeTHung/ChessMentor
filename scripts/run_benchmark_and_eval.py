"""Reproducible synthetic benchmark (seed=42, source='synthetic'), 7-model comparison, and charts.

IMPORTANT: Strictly for technical pipeline verification. Never mixed into real evaluation.
Outputs are stored under gitignored data/private/benchmark_sim_v1/ and artifacts/benchmark_sim_v1/.
"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend.app.ml.evaluator import compare_seven_models, mann_whitney_ab_test
from backend.app.ml.features import (
    DEFAULT_RATING,
    FEATURE_NAMES,
    THEMES,
    build_features,
    default_theme_stats,
    elo_probability,
    update_elo,
    update_theme_stats,
)
from backend.app.ml.predictor import load_model_handle
from backend.app.ml.trainer import train
from scripts.audit_dataset import timestamp

SEED = 42
N_USERS = 36
ATTEMPTS_PER_USER = 50  # 36 * 50 = 1,800 valid practice attempts (matching 36 learners x 1,800 report scale)
PUZZLES_PATH = ROOT / "backend/app/puzzles.json"
ASSESSMENT_PATH = ROOT / "backend/app/assessment_sets.json"
OUT_DATA_DIR = ROOT / "data/private/benchmark_sim_v1"
OUT_ART_DIR = ROOT / "artifacts/benchmark_sim_v1"


def generate_benchmark(seed: int = SEED) -> tuple[list[dict], dict[str, list[float]]]:
    rng = np.random.default_rng(seed)
    puzzles_all = json.loads(PUZZLES_PATH.read_text(encoding="utf-8"))
    reserved = set()
    if ASSESSMENT_PATH.exists():
        aset = json.loads(ASSESSMENT_PATH.read_text(encoding="utf-8"))
        for form in ("A", "B"):
            reserved.update(entry["puzzle_id"] for entry in aset.get(form, []))
    pool = [p for p in puzzles_all if p["id"] not in reserved]
    if len(pool) < 1800:
        raise ValueError(f"Expected >= 1800 eligible practice puzzles, got {len(pool)}")

    # Assign disjoint position groups upfront: ~70% train / ~15% val / ~15% test
    order = rng.permutation(len(pool))
    group_split: dict[str, str] = {}
    n_train_groups = int(len(pool) * 0.70)
    n_val_groups = int(len(pool) * 0.15)
    for pos, idx in enumerate(order):
        grp = pool[int(idx)]["position_group"]
        if pos < n_train_groups:
            group_split[grp] = "train"
        elif pos < n_train_groups + n_val_groups:
            group_split[grp] = "validation"
        else:
            group_split[grp] = "test"

    by_split = {"train": [], "validation": [], "test": []}
    for p in pool:
        by_split[group_split[p["position_group"]]].append(p)

    # Create 36 synthetic learners (18 personalized, 18 fixed)
    users = []
    for i in range(N_USERS):
        group = "personalized" if i < N_USERS // 2 else "fixed"
        latent_skill = float(rng.normal(1250.0, 170.0))
        theme_bias = {t: float(rng.normal(0.0, 120.0)) for t in THEMES}
        users.append(
            {
                "id": f"10000000-0000-4000-8000-{i + 1:012d}",
                "group": group,
                "latent_skill": latent_skill,
                "theme_bias": theme_bias,
                "elo": DEFAULT_RATING,
                "theme_stats": default_theme_stats(),
                "history": [],
                "seen_groups": set(),
            }
        )

    # Schedule chronological waves matching 1260 train / ~270 val / ~270 test
    train_steps = 35  # 36 * 35 = 1260
    val_steps = 8     # 36 * 8  = 288
    test_steps = 7    # 36 * 7  = 252 (total = 1800)
    wave_plan = [("train", train_steps), ("validation", val_steps), ("test", test_steps)]

    base_dt = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    records: list[dict] = []
    tick = 0

    for split_name, steps in wave_plan:
        candidates = by_split[split_name]
        for _ in range(steps):
            for u in users:
                # Pick an unseen puzzle from this split's disjoint pool
                eligible = [p for p in candidates if p["position_group"] not in u["seen_groups"]]
                if u["group"] == "personalized" and rng.random() < 0.80:
                    weakest = min(
                        THEMES,
                        key=lambda t: u["theme_stats"][t]["alpha"] / (u["theme_stats"][t]["alpha"] + u["theme_stats"][t]["beta"]),
                    )
                    themed = [p for p in eligible if weakest in p["themes"]]
                    sub = themed if themed else eligible
                    chosen = min(sub, key=lambda p: abs(elo_probability(p["rating"], u["elo"]) - 0.65))
                else:
                    # Control or explore: random unseen puzzle near initial rating
                    target = 1250.0 if u["group"] == "fixed" else u["elo"]
                    sample_idx = rng.choice(len(eligible), size=min(12, len(eligible)), replace=False)
                    subset = [eligible[int(k)] for k in sample_idx]
                    chosen = min(subset, key=lambda p: abs(p["rating"] - target))

                started_dt = base_dt + timedelta(seconds=tick * 15)
                started_iso = started_dt.isoformat().replace("+00:00", "Z")
                feats = build_features(
                    u["history"],
                    chosen,
                    as_of=started_iso,
                    profile_theme_stats=u["theme_stats"],
                )

                # Latent solve probability (unknown to models)
                bias = float(np.mean([u["theme_bias"][t] for t in chosen["themes"] if t in u["theme_bias"]]))
                effective_rating = u["latent_skill"] + bias + (len(u["history"]) * 1.5 if u["group"] == "personalized" else 0.8 * len(u["history"]))
                true_p = 1.0 / (1.0 + 10.0 ** ((chosen["rating"] - effective_rating) / 400.0))
                solved_raw = bool(rng.random() < true_p)
                hint_count = 0
                if not solved_raw and rng.random() < 0.25:
                    hint_count = 1
                    status = "solved_with_hint"
                elif solved_raw:
                    status = "solved_no_hint"
                else:
                    r_fail = rng.random()
                    status = "failed" if r_fail < 0.82 else ("abandoned" if r_fail < 0.92 else "timeout")
                label = 1 if status == "solved_no_hint" else 0

                duration_ms = int(np.clip(rng.normal(48000 if solved_raw else 75000, 18000), 6000, 295000))
                if status == "timeout":
                    duration_ms = 300000
                ended_dt = started_dt + timedelta(milliseconds=duration_ms)
                ended_iso = ended_dt.isoformat().replace("+00:00", "Z")

                elo_before = u["elo"]
                records.append(
                    {
                        "attempt_id": str(uuid4()),
                        "user_id": u["id"],
                        "puzzle_id": chosen["id"],
                        "position_group": chosen["position_group"],
                        "status": status,
                        "label": label,
                        "source": "synthetic",
                        "consent": True,
                        "started_at": started_iso,
                        "ended_at": ended_iso,
                        "duration_ms": duration_ms,
                        "hint_count": hint_count,
                        "split": split_name,
                        "features_as_of": started_iso,
                        "features": feats,
                        "learner_rating_before": round(elo_before, 4),
                    }
                )

                u["seen_groups"].add(chosen["position_group"])
                u["history"].append(
                    {
                        "status": status,
                        "mode": "practice",
                        "label": label,
                        "hint_count": hint_count,
                        "duration_ms": duration_ms,
                        "ended_at": ended_iso,
                        "themes": chosen["themes"],
                    }
                )
                u["elo"], _ = update_elo(u["elo"], chosen["rating"], label)
                u["theme_stats"] = update_theme_stats(u["theme_stats"], chosen["themes"], label)
                tick += 1

    # Simulated Pre/Post scores (/12)
    ab_deltas = {"personalized": [], "fixed": []}
    for u in users:
        base_p = 1.0 / (1.0 + 10.0 ** ((1295.0 - u["latent_skill"]) / 400.0))
        pre = int(rng.binomial(12, float(np.clip(base_p, 0.1, 0.9))))
        post_p = 1.0 / (1.0 + 10.0 ** ((1295.0 - (u["latent_skill"] + (60.0 if u["group"] == "personalized" else 55.0))) / 400.0))
        post = int(rng.binomial(12, float(np.clip(post_p, 0.1, 0.9))))
        ab_deltas[u["group"]].append(float(post - pre))

    return records, ab_deltas


def verify_structural_integrity(records: list[dict]) -> dict:
    ids, exposures, groups = set(), set(), {}
    times = {"train": [], "validation": [], "test": []}
    errors = []
    for idx, row in enumerate(records, 1):
        if row["attempt_id"] in ids:
            errors.append(f"row {idx}: duplicate attempt_id")
        ids.add(row["attempt_id"])
        pair = (row["user_id"], row["position_group"])
        if pair in exposures:
            errors.append(f"row {idx}: duplicate first exposure")
        exposures.add(pair)
        if row["duration_ms"] > 300000 or row["hint_count"] > 1:
            errors.append(f"row {idx}: boundary violated")
        if row["label"] != int(row["status"] == "solved_no_hint"):
            errors.append(f"row {idx}: label mismatch")
        if set(row["features"].keys()) != set(FEATURE_NAMES):
            errors.append(f"row {idx}: feature mismatch")
        if row["features_as_of"] != row["started_at"]:
            errors.append(f"row {idx}: features_as_of mismatch")
        sp = row["split"]
        grp = row["position_group"]
        if grp in groups and groups[grp] != sp:
            errors.append(f"row {idx}: group crosses splits")
        groups[grp] = sp
        times[sp].append(timestamp(row["started_at"]))

    for earlier, later in (("train", "validation"), ("validation", "test")):
        if max(times[earlier]) >= min(times[later]):
            errors.append(f"non-chronological {earlier}/{later}")
    return {"passed": not errors, "invalid_count": len(errors), "errors": errors[:10]}


def save_charts(comp: dict, v2_rel_bins: list[dict], ab: dict, chart_dir: Path) -> None:
    chart_dir.mkdir(parents=True, exist_ok=True)
    names = list(comp["models"].keys())
    ll_vals = [comp["models"][n]["log_loss"] for n in names]
    br_vals = [comp["models"][n]["brier"] for n in names]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    axes[0].barh(names, ll_vals, color="#4a5568")
    axes[0].set_title("Log Loss (Holdout Test, Synthetic)")
    axes[0].invert_yaxis()
    axes[1].barh(names, br_vals, color="#2b6cb0")
    axes[1].set_title("Brier Score (Holdout Test, Synthetic)")
    axes[1].invert_yaxis()
    fig.tight_layout()
    fig.savefig(chart_dir / "model_comparison.png", dpi=160)
    plt.close(fig)

    # Reliability + Coefficients
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    xs = [b["mean_predicted"] for b in v2_rel_bins if b["mean_predicted"] is not None]
    ys = [b["mean_actual"] for b in v2_rel_bins if b["mean_actual"] is not None]
    axes[0].plot([0, 1], [0, 1], "--", color="gray", label="Hoàn hảo")
    axes[0].plot(xs, ys, "o-", color="#2f855a", label="LR V2")
    axes[0].set_title("Reliability Curve (5 bins, Synthetic)")
    axes[0].set_xlabel("Xác suất dự đoán TB")
    axes[0].set_ylabel("Tỷ lệ thực tế")
    axes[0].legend()

    coeffs = comp["v2_coefficients"]
    c_names = list(coeffs.keys())
    c_vals = [coeffs[k] for k in c_names]
    axes[1].barh(c_names, c_vals, color=["#2f855a" if v >= 0 else "#c53030" for v in c_vals])
    axes[1].axvline(0, color="black", linewidth=0.8)
    axes[1].set_title("Trọng số chuẩn hóa LR V2")
    fig.tight_layout()
    fig.savefig(chart_dir / "reliability_and_weights.png", dpi=160)
    plt.close(fig)

    # A/B summary
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    labels = ["Cá nhân hóa\n(n=18)", "Đối chứng cố định\n(n=18)"]
    means = [ab["personalized"]["mean"], ab["fixed"]["mean"]]
    ax.bar(labels, means, color=["#2f855a", "#718096"], width=0.5)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_ylabel("Δ (Posttest − Pretest)")
    ax.set_title(f"A/B mô phỏng (Mann-Whitney p={ab['p_value']:.4f})")
    fig.tight_layout()
    fig.savefig(chart_dir / "ab_pre_post.png", dpi=160)
    plt.close(fig)


def main() -> None:
    print("=" * 72)
    print("SYNTHETIC BENCHMARK (source='synthetic', seed=42)")
    print("CHỈ KIỂM CHỨNG KỸ THUẬT PIPELINE — KHÔNG THAY THẾ DỮ LIỆU NGƯỜI THẬT")
    print("=" * 72)

    records, ab_deltas = generate_benchmark(SEED)
    integrity = verify_structural_integrity(records)
    assert integrity["passed"], integrity

    OUT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    snap_path = OUT_DATA_DIR / "attempts.jsonl"
    snap_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")

    # Train V1 (1,000 rows) -> V2 (full 1,260 rows) through Validation Gate
    v1_res = train(
        snap_path,
        {"dataset_version": "benchmark_sim_v1", "seed": SEED, "allow_synthetic": True, "max_train_rows": 1000, "model_id": "bench-v1"},
        artifacts_dir=OUT_ART_DIR,
    )
    v1_handle = load_model_handle(
        {
            "id": "bench-v1",
            "artifact_path": v1_res["artifact_path"],
            "artifact_sha256": v1_res["artifact_sha256"],
            "dataset_version": "benchmark_sim_v1",
            "feature_schema_version": "features-v1",
        }
    )
    v2_res = train(
        snap_path,
        {"dataset_version": "benchmark_sim_v1", "seed": SEED, "allow_synthetic": True, "model_id": "bench-v2"},
        active_model_handle=v1_handle,
        active_train_count=1000,
        artifacts_dir=OUT_ART_DIR,
    )

    train_recs = [r for r in records if r["split"] == "train"]
    val_recs = [r for r in records if r["split"] == "validation"]
    test_recs = [r for r in records if r["split"] == "test"]
    comp = compare_seven_models(train_recs, val_recs, test_recs, seed=SEED, v1_cap=1000)
    ab_res = mann_whitney_ab_test(ab_deltas["personalized"], ab_deltas["fixed"], seed=SEED)

    v2_key = f"Logistic Regression V2 ({len(train_recs)})"
    save_charts(comp, comp["models"][v2_key]["reliability_bins"], ab_res, OUT_ART_DIR / "charts")

    summary = {
        "source": "synthetic_benchmark_only",
        "seed": SEED,
        "integrity": integrity,
        "split_counts": {"train": len(train_recs), "validation": len(val_recs), "test": len(test_recs)},
        "gate_v1": {"status": v1_res["status"], "reason": v1_res["reason"], "val": v1_res["metrics"]["validation"]},
        "gate_v2": {"status": v2_res["status"], "reason": v2_res["reason"], "gate": v2_res["metrics"]["gate"]},
        "seven_models_holdout": comp["models"],
        "v2_coefficients": comp["v2_coefficients"],
        "ab_mann_whitney": ab_res,
    }
    OUT_ART_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = OUT_ART_DIR / "eval_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Integrity: {integrity}")
    print(f"Splits: train={len(train_recs)}, val={len(val_recs)}, test={len(test_recs)}")
    print(f"Gate V1: {v1_res['status']} | Gate V2: {v2_res['status']} ({v2_res['reason']})")
    for name, m in comp["models"].items():
        print(f"  {name:32s} | LL={m['log_loss']:.4f} | Brier={m['brier']:.4f} | AUC={m['roc_auc']}")
    print(f"A/B Mann-Whitney U={ab_res['mann_whitney_u']}, p={ab_res['p_value']:.4f}")
    print(f"Saved summary & charts under {OUT_ART_DIR}")


if __name__ == "__main__":
    main()
