"""Automated tests for TV1: A/B assessment sets, learner profiles, assessments, and progress."""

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
from app.tv1.chess_rules import is_checkmate, is_valid_fen, position_group, validate_and_apply_uci
from app.tv1.db import DEFAULT_ASSESSMENT_PATH, DEFAULT_DEVICE_TOKEN, init_db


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

    def test_learner_crud_idempotency_and_auth_isolation(self) -> None:
        # Missing/invalid token -> 401
        self.assertEqual(self.client.get("/api/v1/learners").status_code, 401)
        self.assertEqual(
            self.client.get("/api/v1/learners", headers={"Authorization": "Bearer wrong"}).status_code,
            401,
        )

        # Invalid name -> 422
        bad = self._create_learner("   ", True)
        self.assertEqual(bad.status_code, 422)

        # Create learner 1 with idempotency key replay
        k1 = str(uuid4())
        r1 = self._create_learner("An_01", True, key=k1)
        self.assertEqual(r1.status_code, 201)
        d1 = r1.json()
        self.assertEqual(d1["profile"]["rating"], 1200.0)
        self.assertEqual(d1["profile"]["theme_stats"]["fork"], {"alpha": 1.0, "beta": 1.0, "count": 0})

        # Replay same key & payload -> identical response, no duplicate user
        r1_dup = self._create_learner("An_01", True, key=k1)
        self.assertEqual(r1_dup.status_code, 201)
        self.assertEqual(r1_dup.json()["user"]["id"], d1["user"]["id"])

        # Same key with different payload -> 409 KEY_REUSED
        r1_reuse = self._create_learner("KhacTen", True, key=k1)
        self.assertEqual(r1_reuse.status_code, 409)
        self.assertEqual(r1_reuse.json()["error"]["code"], "KEY_REUSED")

        # Create learner 2 & verify counterbalanced A/B assignment
        r2 = self._create_learner("Binh_02", False)
        self.assertEqual(r2.status_code, 201)
        d2 = r2.json()
        listed = self.client.get("/api/v1/learners", headers=self.device_hdr).json()
        self.assertEqual(len(listed), 2)

        conn = sqlite3.connect(self.db_path)
        forms = [
            row[0]
            for row in conn.execute("SELECT pretest_form FROM users ORDER BY created_at ASC").fetchall()
        ]
        conn.close()
        self.assertEqual(set(forms), {"A", "B"})

        # Cross-learner isolation -> 403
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

        # Select rotates profile token
        sel = self.client.post(f"/api/v1/learners/{d1['user']['id']}/select", headers=self.device_hdr)
        self.assertEqual(sel.status_code, 200)
        new_token = sel.json()["profile_token"]
        self.assertNotEqual(new_token, d1["profile_token"])
        self.assertEqual(
            self.client.get(f"/api/v1/learners/{d1['user']['id']}/profile", headers=u1_hdr).status_code,
            401,
        )
        new_hdr = {"Authorization": f"Bearer {new_token}"}

        # Progress date range validation
        now = datetime.now(timezone.utc)
        bad_order = self.client.get(
            f"/api/v1/learners/{d1['user']['id']}/progress",
            params={
                "from_at": now.isoformat().replace("+00:00", "Z"),
                "to_at": (now - timedelta(days=1)).isoformat().replace("+00:00", "Z"),
            },
            headers=new_hdr,
        )
        self.assertEqual(bad_order.status_code, 422)

        too_wide = self.client.get(
            f"/api/v1/learners/{d1['user']['id']}/progress",
            params={
                "from_at": (now - timedelta(days=400)).isoformat().replace("+00:00", "Z"),
                "to_at": now.isoformat().replace("+00:00", "Z"),
            },
            headers=new_hdr,
        )
        self.assertEqual(too_wide.status_code, 422)

        # Cascade delete -> 204 + deletion tombstone recorded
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

    def test_full_pretest_and_posttest_lifecycle(self) -> None:
        d = self._create_learner("HocVienA", True).json()
        user_id = d["user"]["id"]
        hdr = {"Authorization": f"Bearer {d['profile_token']}"}

        # Create pretest session
        sess_res = self.client.post(
            "/api/v1/sessions",
            json={"mode": "assessment_pre"},
            headers={**hdr, **_idem()},
        )
        self.assertEqual(sess_res.status_code, 201)
        pre_sid = sess_res.json()["id"]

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

            # Public projections MUST NOT leak server-only fields
            self.assertNotIn("solution_uci", puzzle)
            self.assertNotIn("source_url", puzzle)
            self.assertNotIn("feature_snapshot", rec)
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
                # Illegal move -> 422, board stays unchanged
                ill = self.client.post(
                    f"/api/v1/attempts/{attempt['id']}/moves",
                    json={"uci": "a1a8", "revision": attempt["revision"]},
                    headers={**hdr, **_idem()},
                )
                self.assertEqual(ill.status_code, 422)
                self.assertEqual(ill.json()["error"]["code"], "ILLEGAL_MOVE")

                # Reload recovers exact active attempt
                recov = self.client.get(f"/api/v1/sessions/{pre_sid}", headers=hdr).json()
                self.assertEqual(recov["active_attempt"]["id"], attempt["id"])
                self.assertEqual(recov["active_attempt"]["revision"], 0)

            sol = self.puzzle_map[puzzle["id"]]["solution_uci"]
            if idx == 1:
                # Simulate 300s timeout on attempt 2
                old_ts = (datetime.now(timezone.utc) - timedelta(seconds=305)).isoformat().replace("+00:00", "Z")
                conn = sqlite3.connect(self.db_path)
                conn.execute("UPDATE attempts SET started_at = ? WHERE id = ?", (old_ts, attempt["id"]))
                conn.commit()
                conn.close()
                t_res = self.client.get(f"/api/v1/attempts/{attempt['id']}", headers=hdr)
                self.assertEqual(t_res.status_code, 200)
                self.assertEqual(t_res.json()["status"], "timeout")
                self.assertEqual(t_res.json()["label"], 0)
            elif idx == 2:
                # Submit legal WRONG move -> failed (label=0)
                wrong_move = "a2a3" if puzzle["fen"].split()[1] == "w" else "a7a6"
                mv_res = self.client.post(
                    f"/api/v1/attempts/{attempt['id']}/moves",
                    json={"uci": wrong_move, "revision": attempt["revision"]},
                    headers={**hdr, **_idem()},
                )
                self.assertEqual(mv_res.status_code, 200)
                self.assertFalse(mv_res.json()["accepted"])
                self.assertEqual(mv_res.json()["attempt"]["status"], "failed")
                self.assertEqual(mv_res.json()["attempt"]["label"], 0)
            else:
                # Solve full line (handles both 1-ply and 3-ply auto-reply)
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
                        ply += 2
                    else:
                        self.assertEqual(body["attempt"]["status"], "solved_no_hint")
                        self.assertEqual(body["attempt"]["label"], 1)
                        solved_pre += 1
                        ply += 1

        # 13th recommendation -> 409 CATALOG_EXHAUSTED
        exhausted = self.client.post(
            f"/api/v1/sessions/{pre_sid}/recommendations",
            headers={**hdr, **_idem()},
        )
        self.assertEqual(exhausted.status_code, 409)
        self.assertEqual(exhausted.json()["error"]["code"], "CATALOG_EXHAUSTED")

        # Verify progress separates Pre/Post from Practice (practice metrics remain null / 0)
        prog_pre = self.client.get(f"/api/v1/learners/{user_id}/progress", headers=hdr).json()
        self.assertEqual(prog_pre["attempt_count"], 0)
        self.assertIsNone(prog_pre["no_hint_success_rate"])
        self.assertIsNone(prog_pre["median_duration_ms"])
        self.assertIsNone(prog_pre["mean_hints"])
        self.assertAlmostEqual(prog_pre["pretest_score"], round(solved_pre / 12, 4), places=4)
        self.assertIsNone(prog_pre["posttest_score"])

        # Start posttest -> MUST serve opposite form with disjoint puzzle IDs & position_groups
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

        # Solve first posttest item -> posttest_score becomes 1/12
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
