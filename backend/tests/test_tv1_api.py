"""Automated tests for TV1: A/B assessment sets, canonical 17-table DB, auth, and progress."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.tv1.app import create_app
from app.tv1.bootstrap_device import register_device_token
from app.tv1.chess_rules import is_checkmate, is_valid_fen, position_group, validate_and_apply_uci
from app.tv1.db import DEFAULT_ASSESSMENT_PATH, DEFAULT_DEVICE_TOKEN, init_db, sha256_hex
from app.tv1.routes import tv1_learners_router

EXPECTED_17_TABLES = {
    "devices",
    "users",
    "learner_profiles",
    "puzzles",
    "puzzle_themes",
    "assessment_sets",
    "training_runs",
    "model_versions",
    "training_sessions",
    "recommendations",
    "attempts",
    "move_submissions",
    "interaction_events",
    "hint_events",
    "dataset_snapshots",
    "idempotency_records",
    "deletion_tombstones",
}


def _idem() -> dict[str, str]:
    return {"Idempotency-Key": str(uuid4())}


class TestAssessmentManifest(unittest.TestCase):
    def test_24_balanced_valid_puzzles(self) -> None:
        items = json.loads(DEFAULT_ASSESSMENT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(items), 24)
        groups: set[str] = set()
        for item in items:
            self.assertTrue(is_valid_fen(item["fen"]), item["id"])
            pg = position_group(item["fen"])
            self.assertEqual(pg, item["position_group"])
            self.assertNotIn(pg, groups)
            groups.add(pg)

            cur = item["fen"]
            for uci in item["solution_uci"]:
                cur, _ = validate_and_apply_uci(cur, uci)
            if item["themes"] == ["mate"]:
                self.assertTrue(is_checkmate(cur), f"{item['id']} did not end in mate")
            else:
                self.assertFalse(is_checkmate(cur), f"{item['id']} unexpectedly mated")

        form_a = [p for p in items if p["form_code"] == "A"]
        form_b = [p for p in items if p["form_code"] == "B"]
        self.assertEqual(len(form_a), 12)
        self.assertEqual(len(form_b), 12)
        for form in (form_a, form_b):
            counts = {t: sum(1 for p in form if p["themes"] == [t]) for t in ("fork", "pin", "mate")}
            self.assertEqual(counts, {"fork": 4, "pin": 4, "mate": 4})

        plies_a = sorted(len(p["solution_uci"]) for p in form_a)
        plies_b = sorted(len(p["solution_uci"]) for p in form_b)
        self.assertEqual(plies_a, plies_b)

        mean_a = sum(p["rating"] for p in form_a) / 12
        mean_b = sum(p["rating"] for p in form_b) / 12
        self.assertLessEqual(abs(mean_a - mean_b), 100.0)


class TestTv1Api(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "tv1_test.sqlite"
        os.environ["CHESSMENTOR_DB"] = str(self.db_path)
        os.environ["CHESSMENTOR_DEVICE_TOKEN"] = DEFAULT_DEVICE_TOKEN
        init_db(self.db_path, DEFAULT_ASSESSMENT_PATH)
        self.manifest = json.loads(DEFAULT_ASSESSMENT_PATH.read_text(encoding="utf-8"))
        self.puzzle_map = {p["id"]: p for p in self.manifest}
        self.app = create_app()
        self.client = TestClient(self.app)
        self.device_hdr = {"Authorization": f"Bearer {DEFAULT_DEVICE_TOKEN}"}

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def _create_learner(self, name: str, consent: bool = True, key: str | None = None):
        hdrs = {**self.device_hdr, "Idempotency-Key": key or str(uuid4())}
        return self.client.post(
            "/api/v1/learners",
            json={"display_name": name, "consent": consent},
            headers=hdrs,
        )

    def test_canonical_17_tables_and_router_isolation(self) -> None:
        conn = sqlite3.connect(self.db_path)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        conn.close()
        self.assertEqual(tables, EXPECTED_17_TABLES)

        # Verify zero path+method overlap between tv1_learners_router and TV2 sessions/attempts routers
        tv1_routes = {
            (method, r.path)
            for r in tv1_learners_router.routes
            for method in getattr(r, "methods", set())
        }
        tv2_known_routes = {
            ("POST", "/api/v1/sessions"),
            ("GET", "/api/v1/sessions/{session_id}"),
            ("POST", "/api/v1/sessions/{session_id}/end"),
            ("GET", "/api/v1/attempts/{attempt_id}"),
            ("POST", "/api/v1/attempts/{attempt_id}/moves"),
            ("POST", "/api/v1/attempts/{attempt_id}/hints"),
            ("POST", "/api/v1/attempts/{attempt_id}/finish"),
            ("POST", "/api/v1/attempts/{attempt_id}/events"),
        }
        self.assertEqual(tv1_routes & tv2_known_routes, set())

        # Verify direct router object comparison when python-chess is installed
        try:
            from app.attempts import router as tv2_attempts_router
            from app.sessions import router as tv2_sessions_router

            tv2_routes = {
                (method, r.path)
                for router_obj in (tv2_sessions_router, tv2_attempts_router)
                for r in router_obj.routes
                for method in getattr(r, "methods", set())
            }
            self.assertEqual(tv1_routes & tv2_routes, set())
        except ImportError:
            pass

    def test_tv2_catalog_and_assessment_sets_seeding(self) -> None:
        tv2_db = Path(self._tmp.name) / "tv2_seeded.sqlite"
        init_db(tv2_db)  # Uses TV2 puzzles.json + assessment_sets.json
        conn = sqlite3.connect(tv2_db)
        puzzle_cnt = conn.execute("SELECT COUNT(*) FROM puzzles").fetchone()[0]
        set_a_cnt = conn.execute(
            "SELECT COUNT(*) FROM assessment_sets WHERE form_code = 'A'"
        ).fetchone()[0]
        set_b_cnt = conn.execute(
            "SELECT COUNT(*) FROM assessment_sets WHERE form_code = 'B'"
        ).fetchone()[0]
        conn.close()
        self.assertGreaterEqual(puzzle_cnt, 3000)
        self.assertEqual(set_a_cnt, 12)
        self.assertEqual(set_b_cnt, 12)

    def test_balanced_2x2_bootstrap_and_x_profile_token(self) -> None:
        # Bootstrap a custom device token and verify hashed storage & API auth
        device_id, custom_tok = register_device_token(rotate=True, db_path=self.db_path)
        self.assertTrue(device_id)
        conn = sqlite3.connect(self.db_path)
        stored = conn.execute(
            "SELECT token_hash FROM devices WHERE id = ?", (device_id,)
        ).fetchone()[0]
        conn.close()
        self.assertEqual(stored, sha256_hex(custom_tok))
        self.assertNotEqual(stored, custom_tok)
        self.assertEqual(
            self.client.get("/api/v1/learners", headers={"Authorization": f"Bearer {custom_tok}"}).status_code,
            200,
        )
        # X-Device-Token header matches src/shared/api/client.ts
        self.assertEqual(
            self.client.get("/api/v1/learners", headers={"X-Device-Token": custom_tok}).status_code,
            200,
        )

        # Create 4 learners -> balanced 2x2 block of (experiment_group, pretest_form)
        created = [self._create_learner(f"HV_{i}", consent=(i != 1)).json() for i in range(4)]
        # Single-blind A/B: public User payload MUST omit experiment_group & pretest_form
        for item in created:
            self.assertNotIn("experiment_group", item["user"])
            self.assertNotIn("pretest_form", item["user"])
        for u in self.client.get("/api/v1/learners", headers={"X-Device-Token": custom_tok}).json():
            self.assertNotIn("experiment_group", u)
            self.assertNotIn("pretest_form", u)
        conn = sqlite3.connect(self.db_path)
        pairs = set(
            conn.execute("SELECT experiment_group, pretest_form FROM users").fetchall()
        )
        conn.close()
        self.assertEqual(
            pairs,
            {
                ("personalized", "A"),
                ("fixed", "B"),
                ("personalized", "B"),
                ("fixed", "A"),
            },
        )

        # X-Profile-Token header works identically to Authorization: Bearer
        u0_id = created[0]["user"]["id"]
        x_hdr = {"X-Profile-Token": created[0]["profile_token"]}
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{u0_id}/profile", headers=x_hdr).status_code,
            200,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{u0_id}/progress", headers=x_hdr).status_code,
            200,
        )

        # consent=False learner records consent_at_start=0
        u1 = created[1]
        u1_hdr = {"X-Profile-Token": u1["profile_token"]}
        sid = self.client.post(
            "/api/v1/sessions",
            json={"mode": "assessment_pre"},
            headers={**u1_hdr, **_idem()},
        ).json()["id"]
        rec = self.client.post(
            f"/api/v1/sessions/{sid}/recommendations",
            headers={**u1_hdr, **_idem()},
        ).json()
        self.assertFalse(rec["attempt"]["consent_at_start"])

    def test_learner_crud_idempotency_and_auth_isolation(self) -> None:
        self.assertEqual(self.client.get("/api/v1/learners").status_code, 401)
        self.assertEqual(
            self.client.get("/api/v1/learners", headers={"Authorization": "Bearer wrong"}).status_code,
            401,
        )

        bad = self._create_learner("   ", True)
        self.assertEqual(bad.status_code, 422)

        k1 = str(uuid4())
        r1 = self._create_learner("An_01", True, key=k1)
        self.assertEqual(r1.status_code, 201)
        d1 = r1.json()
        self.assertEqual(d1["profile"]["rating"], 1200.0)
        self.assertEqual(d1["profile"]["theme_stats"]["fork"], {"alpha": 1.0, "beta": 1.0, "count": 0})

        r1_dup = self._create_learner("An_01", True, key=k1)
        self.assertEqual(r1_dup.status_code, 201)
        self.assertEqual(r1_dup.json()["user"]["id"], d1["user"]["id"])

        r1_reuse = self._create_learner("KhacTen", True, key=k1)
        self.assertEqual(r1_reuse.status_code, 409)
        self.assertEqual(r1_reuse.json()["error"]["code"], "KEY_REUSED")

        d2 = self._create_learner("Binh_02", False).json()
        u1_hdr = {"Authorization": f"Bearer {d1['profile_token']}"}
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{d2['user']['id']}/profile", headers=u1_hdr).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{d2['user']['id']}/progress", headers=u1_hdr).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/learners/{d2['user']['id']}",
                headers={**u1_hdr, **_idem()},
            ).status_code,
            403,
        )

        sel = self.client.post(f"/api/v1/learners/{d1['user']['id']}/select", headers=self.device_hdr)
        self.assertEqual(sel.status_code, 200)
        new_token = sel.json()["profile_token"]
        self.assertNotEqual(new_token, d1["profile_token"])
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{d1['user']['id']}/profile", headers=u1_hdr).status_code,
            401,
        )
        new_hdr = {"Authorization": f"Bearer {new_token}"}

        now = datetime.now(timezone.utc)
        self.assertEqual(
            self.client.get(
                f"/api/v1/learners/{d1['user']['id']}/progress",
                params={
                    "from_at": now.isoformat().replace("+00:00", "Z"),
                    "to_at": (now - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
                },
                headers=new_hdr,
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/learners/{d1['user']['id']}/progress",
                params={
                    "from_at": (now - timedelta(days=400)).isoformat().replace("+00:00", "Z"),
                    "to_at": now.isoformat().replace("+00:00", "Z"),
                },
                headers=new_hdr,
            ).status_code,
            422,
        )

        deleted = self.client.delete(
            f"/api/v1/learners/{d1['user']['id']}",
            headers={**new_hdr, **_idem()},
        )
        self.assertEqual(deleted.status_code, 204)
        conn = sqlite3.connect(self.db_path)
        tomb_cnt = conn.execute("SELECT COUNT(*) FROM deletion_tombstones").fetchone()[0]
        prof_cnt = conn.execute(
            "SELECT COUNT(*) FROM learner_profiles WHERE user_id = ?", (d1["user"]["id"],)
        ).fetchone()[0]
        conn.close()
        self.assertEqual(tomb_cnt, 1)
        self.assertEqual(prof_cnt, 0)

    def test_progress_excludes_synthetic_practice_attempts(self) -> None:
        d = self._create_learner("ProgUser", True).json()
        user_id = d["user"]["id"]
        hdr = {"Authorization": f"Bearer {d['profile_token']}"}
        now_iso = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        sid = str(uuid4())
        pid = self.manifest[0]["id"]
        fen = self.manifest[0]["fen"]

        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(
            "INSERT INTO training_sessions(id, user_id, mode, status, started_at, ended_at) VALUES (?, ?, 'practice', 'active', ?, NULL)",
            (sid, user_id, now_iso),
        )
        for src, label, dur in (("synthetic", 1, 5000), ("real", 1, 15000), ("real", 0, 25000)):
            rec_id = str(uuid4())
            att_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO recommendations(
                    id, session_id, puzzle_id, model_version_id, policy_version,
                    feature_schema_version, feature_snapshot, predicted_probability, reason, created_at
                ) VALUES (?, ?, ?, NULL, 'baseline-v1', 'features-v1', '{}', 0.5, 'fallback', ?)
                """,
                (rec_id, sid, pid, now_iso),
            )
            conn.execute(
                """
                INSERT INTO attempts(
                    id, session_id, recommendation_id, puzzle_id, model_version_id,
                    status, started_at, ended_at, duration_ms, hint_count, revision,
                    current_fen, next_ply, label, source, consent_at_start
                ) VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, 0, 1, ?, 1, ?, ?, 1)
                """,
                (
                    att_id,
                    sid,
                    rec_id,
                    pid,
                    "solved_no_hint" if label == 1 else "failed",
                    now_iso,
                    now_iso,
                    dur,
                    fen,
                    label,
                    src,
                ),
            )
        conn.commit()
        conn.close()

        prog = self.client.get(f"/api/v1/learners/{user_id}/progress", headers=hdr).json()
        self.assertEqual(prog["attempt_count"], 2)  # excludes synthetic
        self.assertAlmostEqual(prog["no_hint_success_rate"], 0.5, places=4)
        self.assertEqual(prog["median_duration_ms"], 20000)

    def test_full_pretest_and_posttest_lifecycle(self) -> None:
        d = self._create_learner("HocVienA", True).json()
        user_id = d["user"]["id"]
        hdr = {"Authorization": f"Bearer {d['profile_token']}"}

        pre_sid = self.client.post(
            "/api/v1/sessions",
            json={"mode": "assessment_pre"},
            headers={**hdr, **_idem()},
        ).json()["id"]

        seen_pre_ids: list[str] = []
        solved_pre = 0

        for idx in range(12):
            rec_res = self.client.post(
                f"/api/v1/sessions/{pre_sid}/recommendations",
                headers={**hdr, **_idem()},
            )
            self.assertEqual(rec_res.status_code, 201)
            bundle = rec_res.json()
            puzzle = bundle["puzzle"]
            attempt = bundle["attempt"]
            rec = bundle["recommendation"]

            # Public projections MUST NOT leak server-only fields OR active themes
            self.assertNotIn("solution_uci", puzzle)
            self.assertNotIn("source_url", puzzle)
            self.assertNotIn("feature_snapshot", rec)
            self.assertEqual(puzzle["themes"], [])
            seen_pre_ids.append(puzzle["id"])

            # Hint MUST be blocked with 409 in assessments
            hint_res = self.client.post(
                f"/api/v1/attempts/{attempt['id']}/hints",
                json={"level": 1, "revision": attempt["revision"]},
                headers={**hdr, **_idem()},
            )
            self.assertEqual(hint_res.status_code, 409)
            self.assertEqual(hint_res.json()["error"]["code"], "HINT_NOT_ALLOWED")

            if idx == 0:
                ill = self.client.post(
                    f"/api/v1/attempts/{attempt['id']}/moves",
                    json={"uci": "a1a8", "revision": attempt["revision"]},
                    headers={**hdr, **_idem()},
                )
                self.assertEqual(ill.status_code, 422)
                self.assertEqual(ill.json()["error"]["code"], "ILLEGAL_MOVE")

                recov = self.client.get(f"/api/v1/sessions/{pre_sid}", headers=hdr).json()
                self.assertEqual(recov["active_attempt"]["attempt"]["id"], attempt["id"])
                self.assertEqual(recov["active_attempt"]["puzzle"]["themes"], [])
                self.assertIn("remaining_seconds", recov["active_attempt"])

            sol = self.puzzle_map[puzzle["id"]]["solution_uci"]
            if idx == 1:
                old_ts = (datetime.now(timezone.utc) - timedelta(seconds=305)).isoformat().replace("+00:00", "Z")
                conn = sqlite3.connect(self.db_path)
                conn.execute("UPDATE attempts SET started_at = ? WHERE id = ?", (old_ts, attempt["id"]))
                conn.commit()
                conn.close()
                t_res = self.client.get(f"/api/v1/attempts/{attempt['id']}", headers=hdr)
                self.assertEqual(t_res.status_code, 200)
                self.assertEqual(t_res.json()["status"], "timeout")
                self.assertEqual(t_res.json()["label"], 0)
                self.assertEqual(t_res.json()["terminal_themes"], self.puzzle_map[puzzle["id"]]["themes"])
            elif idx == 2:
                wrong_move = "a2a3" if puzzle["fen"].split()[1] == "w" else "a7a6"
                mv_res = self.client.post(
                    f"/api/v1/attempts/{attempt['id']}/moves",
                    json={"uci": wrong_move, "revision": attempt["revision"]},
                    headers={**hdr, **_idem()},
                )
                self.assertEqual(mv_res.status_code, 200)
                self.assertFalse(mv_res.json()["accepted"])
                self.assertEqual(mv_res.json()["attempt"]["status"], "failed")
                self.assertEqual(mv_res.json()["terminal_themes"], self.puzzle_map[puzzle["id"]]["themes"])
            else:
                cur_rev = attempt["revision"]
                ply = 0
                while ply < len(sol):
                    mv_res = self.client.post(
                        f"/api/v1/attempts/{attempt['id']}/moves",
                        json={"uci": sol[ply], "revision": cur_rev},
                        headers={**hdr, **_idem()},
                    )
                    self.assertEqual(mv_res.status_code, 200)
                    body = mv_res.json()
                    self.assertTrue(body["accepted"])
                    cur_rev = body["attempt"]["revision"]
                    if ply + 1 < len(sol):
                        self.assertEqual(body["opponent_uci"], sol[ply + 1])
                        self.assertNotIn("terminal_themes", body)
                        ply += 2
                    else:
                        self.assertEqual(body["attempt"]["status"], "solved_no_hint")
                        self.assertEqual(body["terminal_themes"], self.puzzle_map[puzzle["id"]]["themes"])
                        solved_pre += 1
                        ply += 1

        exhausted = self.client.post(
            f"/api/v1/sessions/{pre_sid}/recommendations",
            headers={**hdr, **_idem()},
        )
        self.assertEqual(exhausted.status_code, 409)
        self.assertEqual(exhausted.json()["error"]["code"], "CATALOG_EXHAUSTED")

        # Session theme_breakdown totals 4 per theme
        pre_detail = self.client.get(f"/api/v1/sessions/{pre_sid}", headers=hdr).json()
        self.assertEqual(sum(v["total"] for v in pre_detail["theme_breakdown"].values()), 12)
        self.assertEqual(sum(v["solved"] for v in pre_detail["theme_breakdown"].values()), solved_pre)

        prog_pre = self.client.get(f"/api/v1/learners/{user_id}/progress", headers=hdr).json()
        self.assertEqual(prog_pre["attempt_count"], 0)
        self.assertIsNone(prog_pre["no_hint_success_rate"])
        self.assertIsNone(prog_pre["median_duration_ms"])
        self.assertIsNone(prog_pre["mean_hints"])
        self.assertAlmostEqual(prog_pre["pretest_score"], round(solved_pre / 12, 4), places=4)
        self.assertIsNone(prog_pre["posttest_score"])

        # Posttest serves opposite form
        post_sid = self.client.post(
            "/api/v1/sessions",
            json={"mode": "assessment_post"},
            headers={**hdr, **_idem()},
        ).json()["id"]
        post_rec = self.client.post(
            f"/api/v1/sessions/{post_sid}/recommendations",
            headers={**hdr, **_idem()},
        ).json()
        post_pid = post_rec["puzzle"]["id"]
        self.assertNotIn(post_pid, seen_pre_ids)
        pre_groups = {self.puzzle_map[pid]["position_group"] for pid in seen_pre_ids}
        self.assertNotIn(self.puzzle_map[post_pid]["position_group"], pre_groups)

        sol = self.puzzle_map[post_pid]["solution_uci"]
        self.client.post(
            f"/api/v1/attempts/{post_rec['attempt']['id']}/moves",
            json={"uci": sol[0], "revision": 0},
            headers={**hdr, **_idem()},
        )
        prog_post = self.client.get(f"/api/v1/learners/{user_id}/progress", headers=hdr).json()
        self.assertAlmostEqual(prog_post["posttest_score"], round(1 / 12, 4), places=4)
        self.assertEqual(prog_post["attempt_count"], 0)


if __name__ == "__main__":
    unittest.main()
