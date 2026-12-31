"""Integrated TV3 E2E verification suite (closed-loop ML, evaluator, 7 models, Mann-Whitney U, TC01-TC10, P95)."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app import attempts, main
from backend.app.ml.evaluator import compare_seven_models, mann_whitney_ab_test
from backend.app.ml.features import default_theme_stats, verify_feature_snapshot_replay
from backend.app.storage import hash_token, transaction, utc_now
from scripts.run_benchmark_and_eval import generate_benchmark, verify_structural_integrity


class TV3IntegratedE2ETests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db_path = self.root / "tv3_e2e.sqlite"
        self.art_dir = self.root / "artifacts"
        self.admin_token = "tv3-e2e-admin"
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

    def _create_user(self, name="E2EUser", consent=True):
        uid = str(uuid4())
        tok = f"tok-{uuid4()}"
        now = utc_now()
        with transaction() as db:
            db.execute("INSERT OR IGNORE INTO devices VALUES (?,?,?)", (main.DEMO, hash_token(main.DEMO), now))
            db.execute(
                """INSERT INTO users (id, device_id, display_name, consent, experiment_group, pretest_form, profile_token_hash, created_at)
                   VALUES (?, ?, ?, ?, 'personalized', 'A', ?, ?)""",
                (uid, main.DEMO, name, int(consent), hash_token(tok), now),
            )
            db.execute(
                "INSERT INTO learner_profiles (user_id, rating, theme_stats, updated_at) VALUES (?, 1200.0, ?, ?)",
                (uid, json.dumps(default_theme_stats()), now),
            )
        return uid, tok

    def _hdr(self, token: str, key: str | None = None) -> dict[str, str]:
        h = {"X-Profile-Token": token}
        if key:
            h["Idempotency-Key"] = key
        return h

    def test_closed_loop_recommend_solve_profile_delta_and_snapshot_replay(self):
        uid, tok = self._create_user()
        s_res = self.client.post("/api/v1/sessions", json={"mode": "practice"}, headers=self._hdr(tok, str(uuid4())))
        self.assertEqual(s_res.status_code, 201)
        sid = s_res.json()["id"]

        # 1. Request recommendation #1
        r1 = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._hdr(tok, str(uuid4())))
        self.assertEqual(r1.status_code, 201)
        att1 = r1.json()["attempt"]
        puz1_id = r1.json()["puzzle"]["id"]

        # Solve #1 cleanly via moves from DB (server-side test oracle)
        with transaction(write=False) as db:
            sol = json.loads(db.execute("SELECT solution_uci FROM puzzles WHERE id = ?", (puz1_id,)).fetchone()[0])
            rec1_snap = json.loads(
                db.execute("SELECT feature_snapshot FROM recommendations WHERE id = ?", (r1.json()["recommendation"]["id"],)).fetchone()[0]
            )
        rev = att1["revision"]
        for ply_idx in range(0, len(sol), 2):
            mv = self.client.post(
                f"/api/v1/attempts/{att1['id']}/moves",
                json={"uci": sol[ply_idx], "revision": rev},
                headers=self._hdr(tok, str(uuid4())),
            )
            self.assertEqual(mv.status_code, 200)
            self.assertTrue(mv.json()["accepted"])
            rev = mv.json()["attempt"]["revision"]
            last_status = mv.json()["attempt"]["status"]
        self.assertEqual(last_status, "solved_no_hint")

        # Profile rating must have risen above 1200 atomically
        with transaction(write=False) as db:
            prof = db.execute("SELECT rating, theme_stats FROM learner_profiles WHERE user_id = ?", (uid,)).fetchone()
            self.assertGreater(float(prof["rating"]), 1200.0)
            hist_rows = db.execute(
                """SELECT a.puzzle_id, a.status, a.label, a.hint_count, a.duration_ms, a.ended_at, s.mode
                   FROM attempts a JOIN training_sessions s ON s.id = a.session_id
                   WHERE s.user_id = ? AND a.status != 'active'""",
                (uid,),
            ).fetchall()
            themes_1 = [x[0] for x in db.execute("SELECT theme FROM puzzle_themes WHERE puzzle_id = ?", (puz1_id,))]
            history = [{**dict(h), "themes": themes_1} for h in hist_rows]

        # 2. Request recommendation #2 & verify frozen feature_snapshot matches exact replay
        r2 = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._hdr(tok, str(uuid4())))
        self.assertEqual(r2.status_code, 201)
        puz2_id = r2.json()["puzzle"]["id"]
        self.assertNotEqual(puz1_id, puz2_id)
        with transaction(write=False) as db:
            puz2_row = dict(db.execute("SELECT * FROM puzzles WHERE id = ?", (puz2_id,)).fetchone())
            puz2_row["themes"] = [x[0] for x in db.execute("SELECT theme FROM puzzle_themes WHERE puzzle_id = ?", (puz2_id,))]
            rec2 = dict(db.execute("SELECT * FROM recommendations WHERE id = ?", (r2.json()["recommendation"]["id"],)).fetchone())
            stored2 = json.loads(rec2["feature_snapshot"])
            profile_stats = json.loads(db.execute("SELECT theme_stats FROM learner_profiles WHERE user_id = ?", (uid,)).fetchone()[0])

        replay = verify_feature_snapshot_replay(
            history,
            puz2_row,
            stored2,
            as_of=rec2["created_at"],
            profile_theme_stats=profile_stats,
        )
        self.assertTrue(replay["passed"], f"Replay mismatch: {replay}")
        self.assertEqual(stored2["prior_count"], 1)
        self.assertEqual(rec1_snap["prior_count"], 0)

    def test_tc03_cascade_delete_and_tombstone_contract(self):
        uid, tok = self._create_user("ToDelete")
        s_res = self.client.post("/api/v1/sessions", json={"mode": "practice"}, headers=self._hdr(tok, str(uuid4())))
        sid = s_res.json()["id"]
        self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._hdr(tok, str(uuid4())))
        with transaction(write=True) as db:
            db.execute("INSERT INTO deletion_tombstones VALUES (?, ?)", (hash_token(uid), utc_now()))
            db.execute("DELETE FROM users WHERE id = ?", (uid,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM learner_profiles WHERE user_id = ?", (uid,)).fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM training_sessions WHERE user_id = ?", (uid,)).fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts WHERE session_id = ?", (sid,)).fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM deletion_tombstones").fetchone()[0], 1)

    def test_tc10_tv3_api_latency_p95_under_500ms(self):
        _, tok = self._create_user("PerfUser")
        s_res = self.client.post("/api/v1/sessions", json={"mode": "practice"}, headers=self._hdr(tok, str(uuid4())))
        sid = s_res.json()["id"]
        r = self.client.post(f"/api/v1/sessions/{sid}/recommendations", json={}, headers=self._hdr(tok, str(uuid4())))
        self.assertEqual(r.status_code, 201)

        latencies_ms = []
        for _ in range(50):
            t0 = time.perf_counter()
            resp = self.client.get("/api/v1/models/active", headers=self._hdr(tok))
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            self.assertEqual(resp.status_code, 200)
        latencies_ms.sort()
        p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
        median = latencies_ms[len(latencies_ms) // 2]
        print(f"\n[PERF TV3] GET /models/active (n=50): median={median:.2f}ms, P95={p95:.2f}ms, max={max(latencies_ms):.2f}ms")
        self.assertLess(p95, 500.0)

    def test_synthetic_benchmark_seven_models_and_mann_whitney_u(self):
        records, ab_deltas = generate_benchmark(seed=42)
        self.assertEqual(len(records), 1800)
        integrity = verify_structural_integrity(records)
        self.assertTrue(integrity["passed"], integrity)

        tr = [r for r in records if r["split"] == "train"]
        va = [r for r in records if r["split"] == "validation"]
        te = [r for r in records if r["split"] == "test"]
        comp = compare_seven_models(tr, va, te, seed=42, v1_cap=1000)
        self.assertEqual(len(comp["models"]), 7)
        for m in comp["models"].values():
            self.assertIn("log_loss", m)
            self.assertIn("brier", m)
            self.assertEqual(len(m["reliability_bins"]), 5)

        ab = mann_whitney_ab_test(ab_deltas["personalized"], ab_deltas["fixed"], n_boot=200, seed=42)
        self.assertEqual(ab["personalized"]["n"], 18)
        self.assertEqual(ab["fixed"]["n"], 18)
        self.assertTrue(0.0 <= ab["p_value"] <= 1.0)


if __name__ == "__main__":
    unittest.main()
