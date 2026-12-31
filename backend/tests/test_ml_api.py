"""API and training lifecycle tests for TV3 (T11 + T12)."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import numpy as np

from backend.app import attempts, main
from backend.app.ml.features import FEATURE_NAMES, FEATURE_SCHEMA_VERSION, default_theme_stats
from backend.app.ml.predictor import compute_file_sha256
from backend.app.ml.trainer import train
from backend.app.storage import hash_token, transaction, utc_now


def _write_jsonl_snapshot(path: Path, n_train: int, n_val: int, *, seed: int = 42, source: str = "real", strong_signal: bool = True) -> str:
    rng = np.random.default_rng(seed)
    rows = []
    base_dt = datetime(2026, 12, 1, 8, 0, 0, tzinfo=timezone.utc)
    for i in range(n_train + n_val):
        split = "train" if i < n_train else "validation"
        rating = float(rng.integers(900, 1600))
        plies = int(rng.integers(1, 7))
        t_idx = int(rng.integers(0, 3))
        hints = float(rng.choice([0.0, 0.2, 0.5, 0.8]))
        dur = float(rng.integers(10000, 120000))
        mastery = float(rng.uniform(0.25, 0.85))
        if strong_signal:
            logit = -1.8 * ((rating - 1250.0) / 180.0) - 0.9 * hints - 0.5 * ((dur - 60000.0) / 30000.0) + 1.4 * (mastery - 0.5)
        else:
            logit = 0.0
        prob = 1.0 / (1.0 + np.exp(-logit))
        label = int(rng.random() < prob)
        st = (base_dt + timedelta(minutes=i * 2)).isoformat().replace("+00:00", "Z")
        en = (base_dt + timedelta(minutes=i * 2, seconds=30)).isoformat().replace("+00:00", "Z")
        rows.append(
            {
                "attempt_id": str(uuid4()),
                "user_id": f"00000000-0000-4000-8000-{i % 20:012d}",
                "puzzle_id": f"lichess:s{i}",
                "position_group": f"grp-{split}-{i}",
                "status": "solved_no_hint" if label == 1 else "failed",
                "label": label,
                "source": source,
                "consent": True,
                "started_at": st,
                "ended_at": en,
                "duration_ms": 30000,
                "hint_count": 0,
                "split": split,
                "features_as_of": st,
                "features": {
                    "puzzle_rating": rating,
                    "solution_plies": plies,
                    "theme_fork": 1 if t_idx == 0 else 0,
                    "theme_pin": 1 if t_idx == 1 else 0,
                    "theme_mate": 1 if t_idx == 2 else 0,
                    "prior_count": int(i % 40),
                    "prior_no_hint_rate": round(float(rng.uniform(0.2, 0.85)), 4),
                    "prior_mean_hints": round(hints, 4),
                    "prior_median_duration_ms": round(dur, 1),
                    "theme_mastery": round(mastery, 4),
                },
            }
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TV3MLApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db_path = self.root / "tv3_api.sqlite"
        self.art_dir = self.root / "artifacts"
        self.admin_token = "secret-admin-test-token"
        env = patch.dict(
            "os.environ",
            CHESSMENTOR_DB=str(self.db_path),
            CHESSMENTOR_ADMIN_TOKEN=self.admin_token,
        )
        env.start()
        self.addCleanup(env.stop)
        patch_art = patch("backend.app.ml.trainer.DEFAULT_ARTIFACTS_DIR", self.art_dir)
        patch_art.start()
        self.addCleanup(patch_art.stop)
        self.addCleanup(attempts.set_attempt_finalizer, None)
        client = TestClient(main.app)
        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)

    def _create_user(self, name="An", experiment_group="personalized", pretest_form="A", consent=True, rating=1200.0):
        uid = str(uuid4())
        tok = f"prof-{uuid4()}"
        now = utc_now()
        with transaction() as db:
            db.execute("INSERT OR IGNORE INTO devices VALUES (?,?,?)", (main.DEMO, hash_token(main.DEMO), now))
            db.execute(
                """INSERT INTO users (id, device_id, display_name, consent, experiment_group, pretest_form, profile_token_hash, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (uid, main.DEMO, name, int(consent), experiment_group, pretest_form, hash_token(tok), now),
            )
            db.execute(
                "INSERT INTO learner_profiles (user_id, rating, theme_stats, updated_at) VALUES (?, ?, ?, ?)",
                (uid, rating, json.dumps(default_theme_stats()), now),
            )
        return uid, tok

    def _headers(self, token: str, key: str | None = None, kind: str = "profile") -> dict[str, str]:
        h = {"X-Admin-Token": token} if kind == "admin" else {"X-Profile-Token": token}
        if key is not None:
            h["Idempotency-Key"] = key
        return h

    def test_recommendation_lifecycle_same_timestamp_privacy_and_idempotency(self):
        _, tok = self._create_user("An", experiment_group="personalized")
        s_res = self.client.post("/api/v1/sessions", json={"mode": "practice"}, headers=self._headers(tok, str(uuid4())))
        self.assertEqual(s_res.status_code, 201)
        sid = s_res.json()["id"]

        key = str(uuid4())
        r1 = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._headers(tok, key))
        self.assertEqual(r1.status_code, 201)
        body = r1.json()
        # Same timestamp invariant required by audit_dataset.py
        self.assertEqual(body["recommendation"]["created_at"], body["attempt"]["started_at"])
        # Privacy checks
        self.assertNotIn("feature_snapshot", body["recommendation"])
        self.assertNotIn("solution_uci", body["puzzle"])
        self.assertNotIn("source_url", body["puzzle"])
        self.assertEqual(body["puzzle"]["themes"], [])
        self.assertTrue(body["used_fallback"])
        self.assertIsNone(body["recommendation"]["model_version_id"])

        # Replay returns identical response
        r_replay = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._headers(tok, key))
        self.assertEqual(r_replay.status_code, 201)
        self.assertEqual(r_replay.json()["attempt"]["id"], body["attempt"]["id"])

        # Different key while active returns 409 ACTIVE_ATTEMPT
        r_conflict = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._headers(tok, str(uuid4())))
        self.assertEqual(r_conflict.status_code, 409)
        self.assertEqual(r_conflict.json()["error"]["code"], "ACTIVE_ATTEMPT")

        # Verify frozen feature_snapshot inside SQLite matches exact 10 features
        with transaction(write=False) as db:
            snap = json.loads(
                db.execute("SELECT feature_snapshot FROM recommendations WHERE id = ?", (body["recommendation"]["id"],)).fetchone()[0]
            )
        self.assertEqual(tuple(snap.keys()), FEATURE_NAMES)

        # GET /models/active returns fallback=true when no model exists
        m_res = self.client.get("/api/v1/models/active", headers=self._headers(tok))
        self.assertEqual(m_res.status_code, 200)
        self.assertEqual(m_res.json(), {"model": None, "fallback": True})

    def test_fixed_group_and_assessment_form_ab_order(self):
        # Fixed control user
        _, tok_f = self._create_user("FixedUser", experiment_group="fixed", pretest_form="B")
        s_res = self.client.post("/api/v1/sessions", json={"mode": "practice"}, headers=self._headers(tok_f, str(uuid4())))
        sid = s_res.json()["id"]
        rec = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._headers(tok_f, str(uuid4())))
        self.assertEqual(rec.status_code, 201)
        self.assertEqual(rec.json()["recommendation"]["reason"], "fallback")
        self.assertIn("fixed", rec.json()["explanation"])

        # Assessment pretest Form B -> 1st puzzle must match Form B position_order=1
        sa_res = self.client.post("/api/v1/sessions", json={"mode": "assessment_pre"}, headers=self._headers(tok_f, str(uuid4())))
        self.assertEqual(sa_res.status_code, 201)
        sa_id = sa_res.json()["id"]
        ra = self.client.post(f"/api/v1/sessions/{sa_id}/recommendations", json={}, headers=self._headers(tok_f, str(uuid4())))
        self.assertEqual(ra.status_code, 201)
        self.assertEqual(ra.json()["recommendation"]["reason"], "assessment")
        with transaction(write=False) as db:
            expected_pid = db.execute("SELECT puzzle_id FROM assessment_sets WHERE form_code='B' AND position_order=1").fetchone()[0]
        self.assertEqual(ra.json()["puzzle"]["id"], expected_pid)

    def test_admin_training_run_reject_accept_tamper_fallback_and_rollback(self):
        _, tok_p = self._create_user("Learner")

        # Unauthorized without admin token
        r_unauth = self.client.get("/api/admin/overview")
        self.assertEqual(r_unauth.status_code, 401)

        # Future cutoff rejected 422
        future = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat().replace("+00:00", "Z")
        r_fut = self.client.post(
            "/api/v1/admin/training-runs",
            json={"dataset_version": "snap-small", "cutoff_at": future, "seed": 42},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(r_fut.status_code, 422)

        # TC09: small real snapshot -> 202 queued -> rejected safely
        small_snap = self.root / "snap_small.jsonl"
        sha_small = _write_jsonl_snapshot(small_snap, n_train=60, n_val=30, seed=42, source="real")
        past_cutoff = "2026-12-20T00:00:00Z"
        with transaction() as db:
            db.execute(
                "INSERT INTO dataset_snapshots VALUES ('snap-small', ?, ?, '{\"real\": 90}', ?)",
                (sha_small, past_cutoff, str(small_snap)),
            )
        r_small = self.client.post(
            "/api/v1/admin/training-runs",
            json={"dataset_version": "snap-small", "cutoff_at": past_cutoff, "seed": 42},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(r_small.status_code, 202)
        run_small_id = r_small.json()["id"]
        st_small = self.client.get(f"/api/v1/admin/training-runs/{run_small_id}", headers=self._headers(self.admin_token, kind="admin"))
        self.assertEqual(st_small.status_code, 200)
        self.assertEqual(st_small.json()["status"], "rejected")
        self.assertIn("1000", st_small.json()["reason"])

        # Valid 1000 train + 120 val real snapshot -> V1 accepted
        snap_v1 = self.root / "snap_v1.jsonl"
        sha_v1 = _write_jsonl_snapshot(snap_v1, n_train=1000, n_val=120, seed=42, source="real", strong_signal=False)
        with transaction() as db:
            db.execute(
                "INSERT INTO dataset_snapshots VALUES ('snap-v1', ?, ?, '{\"real\": 1120}', ?)",
                (sha_v1, past_cutoff, str(snap_v1)),
            )
        r_v1 = self.client.post(
            "/api/v1/admin/training-runs",
            json={"dataset_version": "snap-v1", "cutoff_at": past_cutoff, "seed": 42},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(r_v1.status_code, 202)
        st_v1 = self.client.get(f"/api/v1/admin/training-runs/{r_v1.json()['id']}", headers=self._headers(self.admin_token, kind="admin"))
        self.assertEqual(st_v1.json()["status"], "accepted")

        # GET /models/active returns model without artifact_path
        act1 = self.client.get("/api/v1/models/active", headers=self._headers(tok_p)).json()
        self.assertFalse(act1["fallback"])
        self.assertNotIn("artifact_path", act1["model"])
        v1_id = act1["model"]["id"]

        # Valid second run with strong signal passes Validation Gate (V2 becomes active)
        snap_v2 = self.root / "snap_v2.jsonl"
        sha_v2 = _write_jsonl_snapshot(snap_v2, n_train=1200, n_val=200, seed=7, source="real", strong_signal=True)
        with transaction() as db:
            db.execute(
                "INSERT INTO dataset_snapshots VALUES ('snap-v2', ?, ?, '{\"real\": 1400}', ?)",
                (sha_v2, past_cutoff, str(snap_v2)),
            )
        r_v2 = self.client.post(
            "/api/v1/admin/training-runs",
            json={"dataset_version": "snap-v2", "cutoff_at": past_cutoff, "seed": 7},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(r_v2.status_code, 202)
        st_v2 = self.client.get(f"/api/v1/admin/training-runs/{r_v2.json()['id']}", headers=self._headers(self.admin_token, kind="admin"))
        self.assertEqual(st_v2.json()["status"], "accepted")

        act2 = self.client.get("/api/v1/models/active", headers=self._headers(tok_p)).json()
        self.assertNotEqual(act2["model"]["id"], v1_id)
        v2_id = act2["model"]["id"]

        # Admin overview & rollback back to V1
        ov = self.client.get("/api/admin/overview", headers=self._headers(self.admin_token, kind="admin")).json()
        self.assertEqual(len(ov["models"]), 2)
        rb = self.client.post(
            "/api/admin/models/rollback/activate",
            json={"model_id": "rollback"},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(rb.status_code, 200)
        self.assertEqual(rb.json()["model"]["id"], v1_id)

        # Corrupt V1 file on disk -> GET /models/active falls back safely to Elo!
        with transaction(write=False) as db:
            v1_path = Path(db.execute("SELECT artifact_path FROM model_versions WHERE id=?", (v1_id,)).fetchone()[0])
        v1_path.write_bytes(b"corrupted-model-bytes")
        tampered = self.client.get("/api/v1/models/active", headers=self._headers(tok_p)).json()
        self.assertEqual(tampered, {"model": None, "fallback": True})

        # Reactivate intact V2 succeeds
        re_act = self.client.post(
            f"/api/admin/models/{v2_id}/activate",
            json={"model_id": v2_id},
            headers=self._headers(self.admin_token, str(uuid4()), kind="admin"),
        )
        self.assertEqual(re_act.status_code, 200)
        self.assertEqual(re_act.json()["model"]["id"], v2_id)

        # Direct train() rejects synthetic records unless allow_synthetic=True
        syn_path = self.root / "syn.jsonl"
        _write_jsonl_snapshot(syn_path, n_train=1000, n_val=120, source="synthetic")
        res_rej = train(syn_path, {"dataset_version": "syn"}, artifacts_dir=self.art_dir)
        self.assertEqual(res_rej["status"], "rejected")
        self.assertIn("non-real", res_rej["reason"])


if __name__ == "__main__":
    unittest.main()
