"""Prepare external-domain DBE-KT22 attempts JSONL and run an independent ML benchmark.

NOTE:
- Domain is ANU Relational Databases (doi:10.26193/6DZWOH), NOT chess puzzles.
- Reads local raw CSVs from <data-dir>/raw/ (default: data/private/dbe_kt22/raw/, gitignored).
- Never modifies ChessMentor chess catalogs, contracts/v1.json, or benchmark_sim_v1/attempts.jsonl.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ROOT / "data/private/dbe_kt22"
SEED = 42
TIMEOUT_MS = 300_000
REQUIRED_RAW_FILES = (
    "Transaction.csv",
    "Questions.csv",
    "KCs.csv",
    "Question_KC_Relationships.csv",
)
FEATURE_NAMES = [
    "question_difficulty",
    "kc_count",
    "prior_count",
    "prior_no_hint_rate",
    "prior_mean_hints",
    "prior_median_duration_ms",
    "theme_mastery",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_ts(value: str) -> datetime | None:
    s = value.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S.%f %z", "%Y-%m-%d %H:%M:%S %z"):
        try:
            return datetime.strptime(s, fmt).astimezone(timezone.utc)
        except ValueError:
            pass
    return None


def iso_z(dt: datetime) -> str:
    return dt.isoformat().replace("+00:00", "Z")


def run(base_dir: Path, seed: int = SEED) -> dict:
    raw_dir = base_dir / "raw"
    missing = [name for name in REQUIRED_RAW_FILES if not (raw_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing DBE-KT22 raw CSV(s) under {raw_dir}: {', '.join(missing)}"
        )

    rng = np.random.default_rng(seed)

    # Load questions and KCs
    with (raw_dir / "Questions.csv").open(encoding="utf-8-sig", newline="") as f:
        questions = {
            r["id"]: int(r["difficulty"])
            for r in csv.DictReader(f)
            if r.get("difficulty", "").strip() in {"1", "2", "3"}
        }
    q_kcs: dict[str, list[str]] = defaultdict(list)
    with (raw_dir / "Question_KC_Relationships.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            q_kcs[r["question_id"]].append(r["knowledgecomponent_id"])

    # Assign disjoint question splits (70% train / 15% validation / 15% test)
    qids = sorted(questions.keys(), key=int)
    perm = rng.permutation(len(qids))
    q_split: dict[str, str] = {}
    n_train_q = int(len(qids) * 0.70)
    n_val_q = int(len(qids) * 0.15)
    for pos, idx in enumerate(perm):
        qid = qids[int(idx)]
        if pos < n_train_q:
            q_split[qid] = "train"
        elif pos < n_train_q + n_val_q:
            q_split[qid] = "validation"
        else:
            q_split[qid] = "test"

    # Parse and filter raw transactions
    raw_total = 0
    dropped = Counter()
    parsed = []
    with (raw_dir / "Transaction.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            raw_total += 1
            if r.get("is_hidden", "").lower() == "true":
                dropped["is_hidden"] += 1
                continue
            qid = r["question_id"]
            if qid not in questions or not q_kcs.get(qid):
                dropped["missing_question_or_kc"] += 1
                continue
            st = parse_ts(r["start_time"])
            et = parse_ts(r["end_time"])
            if st is None or et is None or et < st:
                dropped["invalid_time_or_neg_dur"] += 1
                continue
            ans_raw = r["answer_state"].strip().lower()
            hint_raw = r["hint_used"].strip().lower()
            if ans_raw not in {"true", "false"} or hint_raw not in {"true", "false"}:
                dropped["invalid_bool"] += 1
                continue
            parsed.append((st, et, r))

    parsed.sort(key=lambda x: (x[0], int(x[2]["id"])))

    # Keep first exposure per (student_id, question_id)
    seen_pairs = set()
    first_exp = []
    for item in parsed:
        _, _, r = item
        pair = (r["student_id"], r["question_id"])
        if pair in seen_pairs:
            dropped["repeat_exposure"] += 1
            continue
        seen_pairs.add(pair)
        first_exp.append(item)

    # Global chronological cutoffs on first-exposure stream
    n_all = len(first_exp)
    c1 = first_exp[int(n_all * 0.70)][0]
    c2 = first_exp[int(n_all * 0.85)][0]

    # Causal replay per student: only attempts with ended_at < started_at enter history
    pending: dict[str, list[tuple[datetime, int, int, int, list[str]]]] = defaultdict(list)
    hist_count: dict[str, int] = defaultdict(int)
    hist_success: dict[str, int] = defaultdict(int)
    hist_hints: dict[str, int] = defaultdict(int)
    hist_durs: dict[str, list[int]] = defaultdict(list)
    kc_alpha: dict[tuple[str, str], float] = defaultdict(lambda: 1.0)
    kc_beta: dict[tuple[str, str], float] = defaultdict(lambda: 1.0)

    out_path = base_dir / "attempts.jsonl"
    split_counts = Counter()
    label_counts = Counter()
    status_counts = Counter()
    rows_by_split: dict[str, list[dict]] = {"train": [], "validation": [], "test": []}

    with out_path.open("w", encoding="utf-8") as out:
        for st, et, r in first_exp:
            sid = r["student_id"]
            qid = r["question_id"]
            kcs = q_kcs[qid]

            still_active = []
            for p_end, p_label, p_hint, p_dur, p_kcs in pending[sid]:
                if p_end < st:
                    hist_count[sid] += 1
                    hist_success[sid] += p_label
                    hist_hints[sid] += p_hint
                    hist_durs[sid].append(p_dur)
                    for kc in p_kcs:
                        kc_alpha[(sid, kc)] += float(p_label)
                        kc_beta[(sid, kc)] += float(1 - p_label)
                else:
                    still_active.append((p_end, p_label, p_hint, p_dur, p_kcs))
            pending[sid] = still_active

            dur_ms = int(round((et - st).total_seconds() * 1000))
            correct = r["answer_state"].strip().lower() == "true"
            hint = 1 if r["hint_used"].strip().lower() == "true" else 0
            if dur_ms >= TIMEOUT_MS:
                status = "timeout"
            elif correct and hint == 0:
                status = "solved_no_hint"
            elif correct and hint == 1:
                status = "solved_with_hint"
            else:
                status = "failed"
            label = 1 if status == "solved_no_hint" else 0

            n_prior = hist_count[sid]
            prior_no_hint_rate = (hist_success[sid] + 1.0) / (n_prior + 2.0)
            prior_mean_hints = (hist_hints[sid] / n_prior) if n_prior > 0 else 0.0
            prior_median_dur = float(statistics.median(hist_durs[sid])) if n_prior > 0 else 60000.0
            mastery_vals = [
                kc_alpha[(sid, kc)] / (kc_alpha[(sid, kc)] + kc_beta[(sid, kc)])
                for kc in kcs
            ]
            theme_mastery = float(sum(mastery_vals) / len(mastery_vals))

            pending[sid].append((et, label, hint, dur_ms, kcs))

            t_split = "train" if st < c1 else ("validation" if st < c2 else "test")
            if t_split != q_split[qid]:
                dropped["cross_split_question_overlap"] += 1
                continue

            row = {
                "attempt_id": f"dbe-tx-{r['id']}",
                "user_id": f"dbe-student-{sid}",
                "question_id": f"dbe-q-{qid}",
                "kc_ids": kcs,
                "status": status,
                "label": label,
                "source": "external_real_dbe_kt22",
                "domain": "relational_databases",
                "consent": True,
                "started_at": iso_z(st),
                "ended_at": iso_z(et),
                "duration_ms": dur_ms,
                "hint_count": hint,
                "split": t_split,
                "features_as_of": iso_z(st),
                "features": {
                    "question_difficulty": float(questions[qid]),
                    "kc_count": int(len(kcs)),
                    "prior_count": int(n_prior),
                    "prior_no_hint_rate": round(prior_no_hint_rate, 6),
                    "prior_mean_hints": round(prior_mean_hints, 6),
                    "prior_median_duration_ms": round(prior_median_dur, 2),
                    "theme_mastery": round(theme_mastery, 6),
                },
            }
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            split_counts[t_split] += 1
            label_counts[f"{t_split}_label_{label}"] += 1
            status_counts[status] += 1
            rows_by_split[t_split].append(row)

    # Verify strict chronology and disjoint question sets
    assert max(r["started_at"] for r in rows_by_split["train"]) < min(r["started_at"] for r in rows_by_split["validation"])
    assert max(r["started_at"] for r in rows_by_split["validation"]) < min(r["started_at"] for r in rows_by_split["test"])
    q_tr = {r["question_id"] for r in rows_by_split["train"]}
    q_va = {r["question_id"] for r in rows_by_split["validation"]}
    q_te = {r["question_id"] for r in rows_by_split["test"]}
    assert q_tr.isdisjoint(q_va) and q_tr.isdisjoint(q_te) and q_va.isdisjoint(q_te)

    def to_xy(rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
        X = np.array([[r["features"][k] for k in FEATURE_NAMES] for r in rows], dtype=np.float64)
        y = np.array([r["label"] for r in rows], dtype=np.int64)
        return X, y

    X_tr, y_tr = to_xy(rows_by_split["train"])
    X_va, y_va = to_xy(rows_by_split["validation"])
    X_te, y_te = to_xy(rows_by_split["test"])

    def metrics(y_true: np.ndarray, prob: np.ndarray) -> dict[str, float]:
        p = np.clip(prob, 1e-6, 1.0 - 1e-6)
        return {
            "log_loss": round(float(log_loss(y_true, p)), 6),
            "brier": round(float(brier_score_loss(y_true, p)), 6),
            "auc": round(float(roc_auc_score(y_true, p)), 6),
        }

    lr_candidates: dict[str, dict[str, float]] = {}
    best_c, best_val_ll, best_lr = None, float("inf"), None
    for c_val in (0.1, 1.0, 10.0):
        pipe = Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=c_val, class_weight=None, max_iter=1000, random_state=seed)),
        ])
        pipe.fit(X_tr, y_tr)
        m = metrics(y_va, pipe.predict_proba(X_va)[:, 1])
        lr_candidates[str(c_val)] = m
        if m["log_loss"] < best_val_ll:
            best_val_ll = m["log_loss"]
            best_c = c_val
            best_lr = pipe

    cut_v1 = int(len(X_tr) * 0.60)
    lr_v1 = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(C=1.0, class_weight=None, max_iter=1000, random_state=seed)),
    ]).fit(X_tr[:cut_v1], y_tr[:cut_v1])
    val_v1 = metrics(y_va, lr_v1.predict_proba(X_va)[:, 1])
    val_v2 = metrics(y_va, best_lr.predict_proba(X_va)[:, 1])
    gate_v2_accepted = (
        val_v1["log_loss"] - val_v2["log_loss"] >= 0.005
        and val_v2["brier"] - val_v1["brier"] <= 0.005
    )

    prior_p = float(y_tr.mean())
    diff_rates = {}
    for d in (1.0, 2.0, 3.0):
        mask = X_tr[:, 0] == d
        diff_rates[d] = float(y_tr[mask].mean()) if mask.any() else prior_p
    test_results = {
        "Prior_Rate": metrics(y_te, np.full_like(y_te, prior_p, dtype=float)),
        "Difficulty_Baseline": metrics(y_te, np.array([diff_rates[d] for d in X_te[:, 0]])),
        "GaussianNB": metrics(y_te, Pipeline([("s", StandardScaler()), ("m", GaussianNB())]).fit(X_tr, y_tr).predict_proba(X_te)[:, 1]),
        "DecisionTree_d5": metrics(y_te, DecisionTreeClassifier(max_depth=5, random_state=seed).fit(X_tr, y_tr).predict_proba(X_te)[:, 1]),
        "kNN_k15": metrics(y_te, Pipeline([("s", StandardScaler()), ("m", KNeighborsClassifier(n_neighbors=15))]).fit(X_tr, y_tr).predict_proba(X_te)[:, 1]),
        "LogReg_V1_60pct": metrics(y_te, lr_v1.predict_proba(X_te)[:, 1]),
        f"LogReg_V2_100pct_C{best_c}": metrics(y_te, best_lr.predict_proba(X_te)[:, 1]),
    }

    coefs = dict(zip(FEATURE_NAMES, [round(float(x), 5) for x in best_lr.named_steps["clf"].coef_[0]]))
    manifest = {
        "dataset": "DBE-KT22 (adapted external real-learner benchmark)",
        "domain": "relational_databases_not_chess",
        "original_doi": "doi:10.26193/6DZWOH",
        "mirror_source": "https://huggingface.co/datasets/Unggi/dbe-kt22_raw_data",
        "mirror_commit": "be0a892587b7758f0741afa5f3863fe2790b36f3",
        "ethics_approval": "ANU HREC 2017/543 (per arXiv:2208.12651v3)",
        "raw_files_sha256": {name: sha256_file(raw_dir / name) for name in REQUIRED_RAW_FILES},
        "raw_transaction_rows": raw_total,
        "dropped": dict(dropped),
        "first_exposure_total": n_all,
        "chronological_cutoffs_utc": {"train_val": iso_z(c1), "val_test": iso_z(c2)},
        "question_counts_by_split": {"train": len(q_tr), "validation": len(q_va), "test": len(q_te)},
        "split_counts": dict(split_counts),
        "label_counts": dict(label_counts),
        "status_counts": dict(status_counts),
        "feature_names": FEATURE_NAMES,
        "seed": seed,
        "note": "Does not match ChessMentor chess-domain contracts/v1.json; kept separate from benchmark_sim_v1/attempts.jsonl.",
    }
    eval_summary = {
        "validation_lr_grid": lr_candidates,
        "best_C": best_c,
        "v1_vs_v2_validation": {
            "v1_60pct_train": val_v1,
            "v2_100pct_train": val_v2,
            "delta_log_loss": round(val_v2["log_loss"] - val_v1["log_loss"], 6),
            "delta_brier": round(val_v2["brier"] - val_v1["brier"], 6),
            "gate_accepted": bool(gate_v2_accepted),
        },
        "test_holdout_comparison": test_results,
        "lr_standardized_coefficients": coefs,
    }
    (base_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (base_dir / "eval_summary.json").write_text(json.dumps(eval_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"split_counts": dict(split_counts), "dropped": dict(dropped), "eval": eval_summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    result = run(args.data_dir, seed=args.seed)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
