"""Unit tests for TV3 ML core (T09 features/anti-leakage, predictor SHA-256 fallback, selector 80/20 & fixed)."""
from pathlib import Path
import json
import math
import tempfile
import unittest

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from backend.app.ml.features import (
    DEFAULT_MEDIAN_DURATION_MS,
    FEATURE_NAMES,
    FEATURE_SCHEMA_VERSION,
    apply_attempt_to_profile,
    build_features,
    default_theme_stats,
    elo_probability,
    update_elo,
    update_theme_stats,
    verify_feature_snapshot_replay,
)
from backend.app.ml.predictor import (
    PROB_EPS,
    compute_file_sha256,
    load_model_handle,
    predict,
    predict_batch,
)
from backend.app.ml.selector import (
    filter_candidates,
    fixed_rating_band,
    select,
    select_assessment_puzzle,
)
from backend.app.storage import init_db, transaction, utc_now


class TV3MLCoreTests(unittest.TestCase):
    def test_cold_start_feature_vector_schema_and_defaults(self):
        puzzle = {
            "id": "lichess:1",
            "rating": 1150,
            "solution_uci": ["e2e4", "e7e5", "g1f3"],
            "themes": ["pin"],
            "position_group": "g1",
        }
        vec = build_features([], puzzle, FEATURE_SCHEMA_VERSION, as_of="2026-12-01T08:00:00Z")
        self.assertEqual(tuple(vec.keys()), FEATURE_NAMES)
        self.assertEqual(vec["puzzle_rating"], 1150.0)
        self.assertEqual(vec["solution_plies"], 3)
        self.assertEqual((vec["theme_fork"], vec["theme_pin"], vec["theme_mate"]), (0, 1, 0))
        self.assertEqual(vec["prior_count"], 0)
        self.assertAlmostEqual(vec["prior_no_hint_rate"], 0.5)
        self.assertAlmostEqual(vec["prior_mean_hints"], 0.0)
        self.assertAlmostEqual(vec["prior_median_duration_ms"], DEFAULT_MEDIAN_DURATION_MS)
        self.assertAlmostEqual(vec["theme_mastery"], 0.5)

    def test_strict_time_cutoff_and_pretest_isolation(self):
        # Attempt A: 08:00 -> 08:02 (MUST NOT leak into B started at 08:01)
        # Attempt P: 07:50 -> 07:52 assessment_pre (MUST NOT leak into practice prior_*)
        # Attempt C: 07:55 -> 07:58 practice solved_with_hint (MUST be included)
        history = [
            {
                "status": "solved_no_hint",
                "mode": "practice",
                "label": 1,
                "hint_count": 0,
                "duration_ms": 12000,
                "ended_at": "2026-12-01T08:02:00Z",
                "themes": ["pin"],
            },
            {
                "status": "solved_no_hint",
                "mode": "assessment_pre",
                "label": 1,
                "hint_count": 0,
                "duration_ms": 5000,
                "ended_at": "2026-12-01T07:52:00Z",
                "themes": ["pin"],
            },
            {
                "status": "solved_with_hint",
                "mode": "practice",
                "label": 0,
                "hint_count": 1,
                "duration_ms": 42000,
                "ended_at": "2026-12-01T07:58:00Z",
                "themes": ["pin"],
            },
            {
                "status": "active",
                "mode": "practice",
                "label": None,
                "hint_count": 0,
                "duration_ms": None,
                "ended_at": None,
                "themes": ["pin"],
            },
        ]
        puzzle = {
            "id": "lichess:B",
            "rating": 1200,
            "solution_uci": ["a2a4"],
            "themes": ["pin"],
            "position_group": "gB",
        }
        vec = build_features(history, puzzle, as_of="2026-12-01T08:01:00Z")
        self.assertEqual(vec["prior_count"], 1)
        self.assertAlmostEqual(vec["prior_no_hint_rate"], (0 + 1) / (1 + 2), places=5)
        self.assertAlmostEqual(vec["prior_mean_hints"], 1.0)
        self.assertAlmostEqual(vec["prior_median_duration_ms"], 42000.0)
        self.assertAlmostEqual(vec["theme_mastery"], 1 / 3, places=5)

        replay_ok = verify_feature_snapshot_replay(history, puzzle, vec, as_of="2026-12-01T08:01:00Z")
        self.assertTrue(replay_ok["passed"])

        tampered = dict(vec)
        tampered["prior_count"] = 2
        replay_bad = verify_feature_snapshot_replay(history, puzzle, tampered, as_of="2026-12-01T08:01:00Z")
        self.assertFalse(replay_bad["passed"])
        self.assertIn("prior_count", replay_bad["mismatches"])

    def test_elo_and_beta_updates_and_atomic_profile_finalizer(self):
        p = elo_probability(1100, 1200)
        self.assertAlmostEqual(p, 0.640, places=3)
        new_r, delta = update_elo(1200, 1100, 1, k=16.0)
        self.assertAlmostEqual(new_r, 1200 + 16 * (1 - p), places=4)
        self.assertAlmostEqual(delta, 16 * (1 - p), places=4)

        stats = update_theme_stats(default_theme_stats(), ["pin"], 1)
        self.assertEqual(stats["pin"], {"alpha": 2.0, "beta": 1.0, "count": 1})
        self.assertEqual(stats["fork"], {"alpha": 1.0, "beta": 1.0, "count": 0})

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "test.sqlite"
            init_db(db_path, seed_catalog=False)
            with transaction_path(db_path) as db:
                now = utc_now()
                db.execute("INSERT INTO devices VALUES ('d1','h1',?)", (now,))
                db.execute(
                    "INSERT INTO users (id,device_id,display_name,consent,created_at) VALUES ('u1','d1','An',1,?)",
                    (now,),
                )
                db.execute(
                    "INSERT INTO learner_profiles VALUES ('u1',1200.0,?,?)",
                    (json.dumps(default_theme_stats()), now),
                )
                db.execute(
                    "INSERT INTO puzzles VALUES ('p1','v1','7k/8/5KQ1/8/8/8/8/8 w - - 0 1','[\"g6g7\"]',1100,'gp1','local:1')"
                )
                db.execute("INSERT INTO puzzle_themes VALUES ('p1','pin')")
                delta_pre = apply_attempt_to_profile(db, {"puzzle_id": "p1"}, "u1", "assessment_pre", 1)
                self.assertIsNotNone(delta_pre)
                self.assertGreater(delta_pre["rating_after"], 1200.0)
                delta_post = apply_attempt_to_profile(db, {"puzzle_id": "p1"}, "u1", "assessment_post", 0)
                self.assertIsNone(delta_post)

    def test_predictor_sha256_verification_and_fallback(self):
        vec = {k: 0.0 for k in FEATURE_NAMES}
        vec["puzzle_rating"] = 1200.0
        vec["solution_plies"] = 2.0
        self.assertAlmostEqual(predict(vec, None, learner_rating=1200.0), 0.5, places=6)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rng = np.random.default_rng(42)
            X = rng.normal(size=(80, len(FEATURE_NAMES)))
            y = (X[:, 0] < 0).astype(int)
            pipe = Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(random_state=42))])
            pipe.fit(X, y)
            model_path = root / "pipeline.joblib"
            joblib.dump(pipe, model_path)
            sha = compute_file_sha256(model_path)
            (root / "manifest.json").write_text(
                json.dumps(
                    {
                        "feature_schema_version": FEATURE_SCHEMA_VERSION,
                        "feature_names": list(FEATURE_NAMES),
                        "artifact_sha256": sha,
                    }
                ),
                encoding="utf-8",
            )
            row = {
                "id": "m1",
                "artifact_path": str(model_path),
                "artifact_sha256": sha,
                "dataset_version": "ds1",
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
            }
            handle = load_model_handle(row)
            self.assertIsNotNone(handle)
            p_val = predict(vec, handle)
            self.assertTrue(PROB_EPS <= p_val <= 1.0 - PROB_EPS)
            self.assertEqual(len(predict_batch([vec, vec], handle)), 2)

            # Corrupt hash must fall back safely (return None)
            bad_row = dict(row, artifact_sha256="0" * 64)
            self.assertIsNone(load_model_handle(bad_row))

            # Missing file must fall back safely
            missing_row = dict(row, artifact_path=str(root / "missing.joblib"))
            self.assertIsNone(load_model_handle(missing_row))

    def test_selector_cold_start_and_ml_profiles_and_fixed_group(self):
        # An weak in pin (3/10 -> 4/12), Binh weak in fork (3/10 -> 4/12)
        candidates = [
            {"id": "P01", "rating": 1000, "themes": ["pin"], "position_group": "gP01"},
            {"id": "P02", "rating": 1100, "themes": ["pin"], "position_group": "gP02"},
            {"id": "F01", "rating": 1100, "themes": ["fork"], "position_group": "gF01"},
            {"id": "M01", "rating": 1200, "themes": ["mate"], "position_group": "gM01"},
        ]
        probs = {c["id"]: elo_probability(c["rating"], 1200.0) for c in candidates}
        an_profile = {
            "rating": 1200.0,
            "theme_stats": {
                "pin": {"alpha": 4.0, "beta": 8.0, "count": 10},
                "fork": {"alpha": 9.0, "beta": 3.0, "count": 10},
                "mate": {"alpha": 7.0, "beta": 5.0, "count": 10},
            },
        }
        binh_profile = {
            "rating": 1200.0,
            "theme_stats": {
                "pin": {"alpha": 9.0, "beta": 3.0, "count": 10},
                "fork": {"alpha": 4.0, "beta": 8.0, "count": 10},
                "mate": {"alpha": 7.0, "beta": 5.0, "count": 10},
            },
        }
        # Find a seed that hits weakness branch (80%)
        sel_an = select(candidates, an_profile, probs, seed=1, experiment_group="personalized", has_model=False)
        sel_binh = select(candidates, binh_profile, probs, seed=1, experiment_group="personalized", has_model=False)
        self.assertEqual(sel_an.reason, "weakness")
        self.assertEqual(sel_an.puzzle["id"], "P02")
        self.assertEqual(sel_binh.puzzle["id"], "F01")

        # Minh (fast, 0 hints) vs Chi (slow, 0.75 hints) with identical Elo rating 1200
        ml_cands = [
            {"id": "P03", "rating": 1020, "themes": ["pin"], "position_group": "g3"},
            {"id": "P04", "rating": 1100, "themes": ["pin"], "position_group": "g4"},
            {"id": "P05", "rating": 1320, "themes": ["pin"], "position_group": "g5"},
        ]
        minh_probs = {"P03": 0.915, "P04": 0.869, "P05": 0.640}
        chi_probs = {"P03": 0.654, "P04": 0.539, "P05": 0.238}
        sel_minh = select(ml_cands, an_profile, minh_probs, seed=1, has_model=True)
        sel_chi = select(ml_cands, an_profile, chi_probs, seed=1, has_model=True)
        self.assertEqual(sel_minh.puzzle["id"], "P05")
        self.assertEqual(sel_chi.puzzle["id"], "P03")

        # Fixed control ignores weak theme / target 0.65 and stays inside pretest band
        sel_fixed = select(
            candidates,
            an_profile,
            probs,
            seed=1,
            experiment_group="fixed",
            fixed_band=fixed_rating_band(1200.0, half_width=50.0),
        )
        self.assertEqual(sel_fixed.reason, "fallback")
        self.assertEqual(sel_fixed.puzzle["id"], "M01")

        # Filtering exclusions & exhausted catalog
        filtered = filter_candidates(candidates, {"gP01"}, {"F01"}, {"M01"})
        self.assertEqual([c["id"] for c in filtered], ["P02"])
        self.assertIsNone(select([], an_profile, {}, seed=1))

        # Assessment fixed order
        ordered = [
            {"id": "B2", "position_order": 2},
            {"id": "B1", "position_order": 1},
        ]
        self.assertEqual(select_assessment_puzzle(ordered, set(), "A").puzzle["id"], "B1")
        self.assertEqual(select_assessment_puzzle(ordered, {"B1"}, "A").puzzle["id"], "B2")
        self.assertIsNone(select_assessment_puzzle(ordered, {"B1", "B2"}, "A"))

        # Validate 80/20 ratio empirically over 500 seeds
        skewed_stats = {
            "rating": 1200.0,
            "theme_stats": {
                "pin": {"alpha": 2.0, "beta": 8.0, "count": 20},
                "fork": {"alpha": 9.0, "beta": 2.0, "count": 2},
                "mate": {"alpha": 8.0, "beta": 2.0, "count": 10},
            },
        }
        weakness_hits = sum(
            1 for s in range(500) if select(candidates, skewed_stats, probs, seed=s).reason == "weakness"
        )
        self.assertTrue(350 <= weakness_hits <= 450, f"Expected ~400/500, got {weakness_hits}")


class transaction_path:
    """Minimal context manager for unit testing against a temporary SQLite file."""

    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        import sqlite3

        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("BEGIN IMMEDIATE")
        return self.db

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.db.commit()
        else:
            self.db.rollback()
        self.db.close()
        return False


if __name__ == "__main__":
    unittest.main()
