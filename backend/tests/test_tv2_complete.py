"""Comprehensive TV2 verification suite (TC01, TC02, TC04-TC08, Sessions/UC06, A/B sets, Finalizer, P95)."""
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
from backend.app.storage import ASSESSMENT_SETS_PATH, hash_token, init_db, transaction, utc_now


class TV2CompleteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db_path = self.root / "tv2_complete.sqlite"
        env = patch.dict("os.environ", CHESSMENTOR_DB=str(self.db_path))
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(attempts.set_attempt_finalizer, None)
        client = TestClient(main.app)
        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)

    def _create_user(self, name="TV2User", consent=True, token=None, pretest_form="A", theme_stats=None):
        uid = str(uuid4())
        tok = token or f"tok-{uuid4()}"
        now = utc_now()
        stats = theme_stats or {
            "fork": {"alpha": 1.0, "beta": 1.0, "count": 0},
            "pin": {"alpha": 1.0, "beta": 1.0, "count": 0},
            "mate": {"alpha": 1.0, "beta": 1.0, "count": 0},
        }
        with transaction() as db:
            db.execute("INSERT OR IGNORE INTO devices VALUES (?,?,?)", (main.DEMO, hash_token(main.DEMO), now))
            db.execute(
                """INSERT INTO users (id, device_id, display_name, consent, experiment_group, pretest_form, profile_token_hash, created_at)
                   VALUES (?, ?, ?, ?, 'personalized', ?, ?, ?)""",
                (uid, main.DEMO, name, int(consent), pretest_form, hash_token(tok), now),
            )
            db.execute(
                "INSERT INTO learner_profiles (user_id, rating, theme_stats, updated_at) VALUES (?, 1200.0, ?, ?)",
                (uid, json.dumps(stats), now),
            )
        return uid, tok

    def _seed_custom_attempt(self, uid: str, fen: str, solution_uci: list[str], themes: list[str], mode="practice"):
        sid = str(uuid4())
        pid = f"local:{uuid4().hex[:8]}"
        rid = str(uuid4())
        aid = str(uuid4())
        now = utc_now()
        group = " ".join(fen.split()[:4])
        with transaction() as db:
            db.execute(
                "INSERT INTO training_sessions (id, user_id, mode, status, started_at, ended_at) VALUES (?, ?, ?, 'active', ?, NULL)",
                (sid, uid, mode, now),
            )
            db.execute(
                "INSERT INTO puzzles (id, dataset_version, fen, solution_uci, rating, position_group, source_url) VALUES (?, 'test-v1', ?, ?, 1200, ?, 'local:test')",
                (pid, fen, json.dumps(solution_uci), group),
            )
            db.executemany(
                "INSERT INTO puzzle_themes (puzzle_id, theme) VALUES (?, ?)",
                [(pid, t) for t in themes],
            )
            db.execute(
                """INSERT INTO recommendations (id, session_id, puzzle_id, model_version_id, policy_version,
                   feature_schema_version, feature_snapshot, predicted_probability, reason, created_at)
                   VALUES (?, ?, ?, NULL, 'baseline-v1', 'features-v1', '{}', 0.65, 'fallback', ?)""",
                (rid, sid, pid, now),
            )
            db.execute(
                """INSERT INTO attempts (id, session_id, recommendation_id, puzzle_id, status, started_at,
                   current_fen, next_ply, hint_count, revision, source, consent_at_start)
                   VALUES (?, ?, ?, ?, 'active', ?, ?, 0, 0, 0, 'real', 1)""",
                (aid, sid, rid, pid, now, fen),
            )
        return sid, aid, pid, rid

    def _hdr(self, token: str, key: str | None = None):
        return {"X-Profile-Token": token, "Idempotency-Key": key or str(uuid4())}

    def test_tc01_schema_17_tables_wal_fk_and_partial_unique_indexes(self):
        expected = {
            "devices", "users", "learner_profiles", "puzzles", "puzzle_themes", "assessment_sets",
            "training_sessions", "recommendations", "attempts", "move_submissions", "interaction_events",
            "hint_events", "training_runs", "model_versions", "dataset_snapshots", "idempotency_records",
            "deletion_tombstones",
        }
        with transaction(write=False) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            self.assertTrue(expected.issubset(tables), f"Missing tables: {expected - tables}")
            self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")

        uid, _ = self._create_user("UniqueIdx")
        sid, _, pid, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction() as db:
                rid2 = str(uuid4())
                now = utc_now()
                db.execute(
                    """INSERT INTO recommendations (id, session_id, puzzle_id, model_version_id, policy_version,
                       feature_schema_version, feature_snapshot, predicted_probability, reason, created_at)
                       VALUES (?, ?, ?, NULL, 'baseline-v1', 'features-v1', '{}', 0.5, 'fallback', ?)""",
                    (rid2, sid, pid, now),
                )
                db.execute(
                    """INSERT INTO attempts (id, session_id, recommendation_id, puzzle_id, status, started_at,
                       current_fen, source, consent_at_start)
                       VALUES (?, ?, ?, ?, 'active', ?, '7k/8/5KQ1/8/8/8/8/8 w - - 0 1', 'real', 1)""",
                    (str(uuid4()), sid, rid2, pid, now),
                )

        # Single active model index
        run_id = str(uuid4())
        now = utc_now()
        with transaction() as db:
            db.execute(
                "INSERT INTO training_runs (id, status, dataset_version, cutoff_at, seed, created_at) VALUES (?, 'accepted', 'ds1', ?, 42, ?)",
                (run_id, now, now),
            )
            db.execute(
                """INSERT INTO model_versions (id, training_run_id, feature_schema_version, dataset_version,
                   artifact_sha256, artifact_path, status, created_at) VALUES (?, ?, 'features-v1', 'ds1', 'sha1', 'p1', 'active', ?)""",
                (str(uuid4()), run_id, now),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            with transaction() as db:
                db.execute(
                    """INSERT INTO model_versions (id, training_run_id, feature_schema_version, dataset_version,
                       artifact_sha256, artifact_path, status, created_at) VALUES (?, ?, 'features-v1', 'ds1', 'sha2', 'p2', 'active', ?)""",
                    (str(uuid4()), run_id, now),
                )

    def test_tc02_idempotency_missing_key_and_extra_forbid(self):
        _, tok = self._create_user("Idem")
        # Missing Idempotency-Key -> 400
        r_missing = self.client.post("/api/v1/sessions", headers={"X-Profile-Token": tok}, json={"mode": "practice"})
        self.assertEqual(r_missing.status_code, 400)
        self.assertEqual(r_missing.json()["error"]["code"], "BAD_REQUEST")

        # Extra forbidden field -> 422 VALIDATION_ERROR envelope
        r_extra = self.client.post(
            "/api/v1/sessions",
            headers=self._hdr(tok),
            json={"mode": "practice", "unexpected_field": 123},
        )
        self.assertEqual(r_extra.status_code, 422)
        self.assertEqual(r_extra.json()["error"]["code"], "VALIDATION_ERROR")

        # Same key + same payload replays identical response
        key = str(uuid4())
        r1 = self.client.post("/api/v1/sessions", headers=self._hdr(tok, key), json={"mode": "practice"})
        r2 = self.client.post("/api/v1/sessions", headers=self._hdr(tok, key), json={"mode": "practice"})
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(r1.json(), r2.json())

        # Same key + different payload -> 409 KEY_REUSED
        r3 = self.client.post("/api/v1/sessions", headers=self._hdr(tok, key), json={"mode": "assessment_pre"})
        self.assertEqual(r3.status_code, 409)
        self.assertEqual(r3.json()["error"]["code"], "KEY_REUSED")

    def test_tc04_privacy_hides_solution_url_and_active_themes(self):
        uid, tok = self._create_user("Privacy")
        sid, aid, _, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        sess_r = self.client.get(f"/api/v1/sessions/{sid}", headers={"X-Profile-Token": tok})
        self.assertEqual(sess_r.status_code, 200)
        bundle = sess_r.json()["active_attempt"]
        self.assertNotIn("solution_uci", bundle["puzzle"])
        self.assertNotIn("source_url", bundle["puzzle"])
        self.assertEqual(bundle["puzzle"]["themes"], [])
        self.assertNotIn("feature_snapshot", bundle["recommendation"])

        demo_r = self.client.post("/api/demo/training/next")
        self.assertEqual(demo_r.status_code, 200)
        demo_data = demo_r.json()
        self.assertNotIn("solution_uci", demo_data["puzzle"])
        self.assertNotIn("source_url", demo_data["puzzle"])
        self.assertEqual(demo_data["puzzle"]["themes"], [])
        self.assertIn("recommendation", demo_data)
        self.assertTrue(demo_data["used_fallback"])

        # After terminal in practice, feedback unlocks solution and themes
        move_r = self.client.post(f"/api/v1/attempts/{aid}/moves", headers=self._hdr(tok), json={"uci": "g6g7", "revision": 0})
        self.assertEqual(move_r.status_code, 200)
        self.assertEqual(move_r.json()["feedback"]["themes"], ["mate"])
        self.assertEqual(move_r.json()["feedback"]["solution_uci"], ["g6g7"])

    def test_tc05_castling_promotion_and_illegal_move(self):
        uid, tok = self._create_user("Rules")
        # Castling e1g1 followed by Black queenside castling e8c8 (f1 rook controls f8) and f1e1
        _, castle_aid, _, _ = self._seed_custom_attempt(
            uid,
            "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
            ["e1g1", "e8c8", "f1e1"],
            ["fork"],
        )
        r_illegal = self.client.post(f"/api/v1/attempts/{castle_aid}/moves", headers=self._hdr(tok), json={"uci": "e1g8", "revision": 0})
        self.assertEqual(r_illegal.status_code, 422)
        self.assertEqual(r_illegal.json()["error"]["code"], "ILLEGAL_MOVE")
        self.assertEqual(self.client.get(f"/api/v1/attempts/{castle_aid}", headers={"X-Profile-Token": tok}).json()["revision"], 0)

        r1 = self.client.post(f"/api/v1/attempts/{castle_aid}/moves", headers=self._hdr(tok), json={"uci": "e1g1", "revision": 0})
        self.assertEqual(r1.status_code, 200, r1.text)
        self.assertTrue(r1.json()["accepted"])
        self.assertEqual(r1.json()["opponent_uci"], "e8c8")
        r2 = self.client.post(f"/api/v1/attempts/{castle_aid}/moves", headers=self._hdr(tok), json={"uci": "f1e1", "revision": 1})
        self.assertEqual(r2.status_code, 200, r2.text)
        self.assertEqual(r2.json()["attempt"]["status"], "solved_no_hint")
        self.assertEqual(r2.json()["attempt"]["label"], 1)

        # Pawn promotion a7a8q
        _, promo_aid, _, _ = self._seed_custom_attempt(
            uid,
            "7k/P7/5K2/8/8/8/8/8 w - - 0 1",
            ["a7a8q"],
            ["mate"],
        )
        rp = self.client.post(f"/api/v1/attempts/{promo_aid}/moves", headers=self._hdr(tok), json={"uci": "a7a8q", "revision": 0})
        self.assertEqual(rp.status_code, 200, rp.text)
        self.assertTrue(rp.json()["accepted"])
        self.assertEqual(rp.json()["attempt"]["status"], "solved_no_hint")

    def test_tc06_weakest_theme_hint_limit_and_assessment_lock(self):
        stats = {
            "fork": {"alpha": 9.0, "beta": 2.0, "count": 9},
            "pin": {"alpha": 2.0, "beta": 8.0, "count": 8},
            "mate": {"alpha": 5.0, "beta": 5.0, "count": 8},
        }
        uid, tok = self._create_user("HintWeak", theme_stats=stats)
        _, aid, _, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["fork", "pin"])

        # Level 2 rejected in MVP
        r_lvl = self.client.post(f"/api/v1/attempts/{aid}/hints", headers=self._hdr(tok), json={"level": 2, "revision": 0})
        self.assertEqual(r_lvl.status_code, 422)

        # Level 1 chooses weakest theme (pin)
        r_h = self.client.post(f"/api/v1/attempts/{aid}/hints", headers=self._hdr(tok), json={"level": 1, "revision": 0})
        self.assertEqual(r_h.status_code, 200, r_h.text)
        self.assertIn("Ghim quân", r_h.json()["content"])

        # Second hint rejected
        r_h2 = self.client.post(f"/api/v1/attempts/{aid}/hints", headers=self._hdr(tok), json={"level": 1, "revision": 1})
        self.assertEqual(r_h2.status_code, 409)
        self.assertEqual(r_h2.json()["error"]["code"], "HINT_LIMIT_REACHED")

        # Assessment post also locks hints (distinct FEN for UNIQUE position_group)
        _, post_aid, _, _ = self._seed_custom_attempt(uid, "6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1", ["e1e8"], ["mate"], mode="assessment_post")
        r_lock = self.client.post(f"/api/v1/attempts/{post_aid}/hints", headers=self._hdr(tok), json={"level": 1, "revision": 0})
        self.assertEqual(r_lock.status_code, 409)
        self.assertEqual(r_lock.json()["error"]["code"], "ASSESSMENT_HINTS_LOCKED")

    def test_tc07_revision_conflict_and_tc08_session_timeout(self):
        uid, tok = self._create_user("ConflictTimeout")
        sid, aid, _, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        rc = self.client.post(f"/api/v1/attempts/{aid}/moves", headers=self._hdr(tok), json={"uci": "g6g7", "revision": 5})
        self.assertEqual(rc.status_code, 409)
        self.assertEqual(rc.json()["error"]["code"], "REVISION_CONFLICT")
        self.assertEqual(rc.json()["error"]["details"]["expected_revision"], 0)

        past = (datetime.now(timezone.utc) - timedelta(seconds=305)).isoformat().replace("+00:00", "Z")
        with transaction() as db:
            db.execute("UPDATE attempts SET started_at = ? WHERE id = ?", (past, aid))
        sr = self.client.get(f"/api/v1/sessions/{sid}", headers={"X-Profile-Token": tok})
        self.assertEqual(sr.status_code, 200)
        self.assertIsNone(sr.json()["active_attempt"])
        self.assertEqual(sr.json()["session_summary"]["timeout"], 1)
        ar = self.client.get(f"/api/v1/attempts/{aid}", headers={"X-Profile-Token": tok})
        self.assertEqual(ar.json()["status"], "timeout")
        self.assertEqual(ar.json()["duration_ms"], 300000)
        self.assertEqual(ar.json()["label"], 0)

    def test_sessions_lifecycle_ownership_and_uc06_end(self):
        uid1, tok1 = self._create_user("Owner")
        _, tok2 = self._create_user("Other")
        # Can create practice, assessment_pre and assessment_post
        for mode in ("practice", "assessment_pre", "assessment_post"):
            rs = self.client.post("/api/v1/sessions", headers=self._hdr(tok1), json={"mode": mode})
            self.assertEqual(rs.status_code, 201, rs.text)
            self.assertEqual(rs.json()["mode"], mode)

        sid, aid, _, _ = self._seed_custom_attempt(uid1, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        # Other profile forbidden
        self.assertEqual(self.client.get(f"/api/v1/sessions/{sid}", headers={"X-Profile-Token": tok2}).status_code, 403)
        self.assertEqual(self.client.post(f"/api/v1/sessions/{sid}/end", headers=self._hdr(tok2)).status_code, 403)

        # End session atomically abandons active attempt
        re = self.client.post(f"/api/v1/sessions/{sid}/end", headers=self._hdr(tok1))
        self.assertEqual(re.status_code, 200, re.text)
        self.assertEqual(re.json()["status"], "completed")
        self.assertEqual(re.json()["session_summary"]["abandoned"], 1)
        att = self.client.get(f"/api/v1/attempts/{aid}", headers={"X-Profile-Token": tok1}).json()
        self.assertEqual((att["status"], att["label"]), ("abandoned", 0))

        # Demo end session endpoint works
        self.client.post("/api/demo/training/next")
        de = self.client.post("/api/demo/training/end")
        self.assertEqual(de.status_code, 200)
        self.assertEqual(de.json()["status"], "completed")
        self.assertEqual(de.json()["session_summary"]["abandoned"], 1)

    def test_assessment_sets_balanced_and_excluded_from_demo_practice(self):
        self.assertTrue(ASSESSMENT_SETS_PATH.exists())
        data = json.loads(ASSESSMENT_SETS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(data["A"]), 12)
        self.assertEqual(len(data["B"]), 12)
        self.assertLessEqual(data["summary"]["rating_diff"], 100.0)
        for form in ("A", "B"):
            themes = [x["primary_theme"] for x in data[form]]
            self.assertEqual(themes.count("fork"), 4)
            self.assertEqual(themes.count("pin"), 4)
            self.assertEqual(themes.count("mate"), 4)

        with transaction(write=False) as db:
            rows = db.execute(
                """SELECT a.form_code, a.puzzle_id, p.position_group
                   FROM assessment_sets a JOIN puzzles p ON p.id = a.puzzle_id"""
            ).fetchall()
            self.assertEqual(len(rows), 24)
            self.assertEqual(len({r["puzzle_id"] for r in rows}), 24)
            self.assertEqual(len({r["position_group"] for r in rows}), 24)
            reserved = {r["puzzle_id"] for r in rows}

        # Ensure demo practice does not draw any puzzle from assessment_sets
        for _ in range(15):
            r = self.client.post("/api/demo/training/next")
            self.assertEqual(r.status_code, 200)
            pid = r.json()["puzzle"]["id"]
            self.assertNotIn(pid, reserved)
            aid = r.json()["id"]
            self.client.post(
                f"/api/v1/attempts/{aid}/finish",
                headers=self._hdr(main.DEMO),
                json={"reason": "abandoned", "revision": 0},
            )

    def test_finalizer_hook_populates_rating_delta_in_feedback(self):
        def fake_finalizer(_db, _att, _uid, _mode, label):
            delta = 8.5 if label == 1 else -7.5
            return {"rating_delta": delta, "rating_after": 1200.0 + delta}

        attempts.set_attempt_finalizer(fake_finalizer)
        uid, tok = self._create_user("Hook")
        _, aid, _, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        r = self.client.post(f"/api/v1/attempts/{aid}/moves", headers=self._hdr(tok), json={"uci": "g6g7", "revision": 0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["feedback"]["rating_delta"], 8.5)
        self.assertEqual(r.json()["feedback"]["rating_after"], 1208.5)

    def test_tc10_api_p95_latency_under_500ms(self):
        uid, tok = self._create_user("Perf")
        sid, aid, _, _ = self._seed_custom_attempt(uid, "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", ["g6g7"], ["mate"])
        lat_attempt, lat_session = [], []
        for _ in range(50):
            t0 = time.perf_counter()
            r1 = self.client.get(f"/api/v1/attempts/{aid}", headers={"X-Profile-Token": tok})
            self.assertEqual(r1.status_code, 200)
            lat_attempt.append((time.perf_counter() - t0) * 1000.0)

            t1 = time.perf_counter()
            r2 = self.client.get(f"/api/v1/sessions/{sid}", headers={"X-Profile-Token": tok})
            self.assertEqual(r2.status_code, 200)
            lat_session.append((time.perf_counter() - t1) * 1000.0)

        lat_attempt.sort()
        lat_session.sort()
        p95_att = lat_attempt[int(0.95 * len(lat_attempt)) - 1]
        p95_ses = lat_session[int(0.95 * len(lat_session)) - 1]
        print(
            f"\n[PERF TV2] GET /attempts: median={lat_attempt[25]:.2f}ms, P95={p95_att:.2f}ms, max={lat_attempt[-1]:.2f}ms"
            f" | GET /sessions: median={lat_session[25]:.2f}ms, P95={p95_ses:.2f}ms, max={lat_session[-1]:.2f}ms"
        )
        self.assertLess(p95_att, 500.0)
        self.assertLess(p95_ses, 500.0)


if __name__ == "__main__":
    unittest.main()
