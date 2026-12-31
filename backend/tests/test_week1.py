"""TV2 HTTP regression suite using only temporary databases."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import chess
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.storage import transaction
from scripts.export_training import export
from scripts.audit_dataset import audit


class TrainingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "test.sqlite"
        env = patch.dict("os.environ", CHESSMENTOR_DB=str(self.db))
        env.start()
        self.addCleanup(env.stop)
        client = TestClient(main.app)
        self.client = client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        self.client.headers["X-Profile-Token"] = main.DEMO
        self.next()

    def next(self):
        ticket = self.client.post("/api/demo/training/next").json()
        self.url = "/api/v1/attempts/" + ticket["id"]
        self.puzzle = next(p for p in main.CATALOG if p["id"] == ticket["puzzle"]["id"])
        self.assertNotIn("solution_uci", ticket["puzzle"])

    def post(self, action, key=None, **data):
        return self.client.post(self.url + "/" + action, json=data,
                                headers={"Idempotency-Key": key or str(uuid4())})

    def test_catalog(self):
        groups = set()
        for puzzle in main.CATALOG:
            board = chess.Board(puzzle["fen"])
            self.assertTrue(board.is_valid())
            group = " ".join(board.fen().split()[:4])
            self.assertEqual(group, puzzle["position_group"])
            groups.add(group)
            self.assertEqual(len(puzzle["solution_uci"]) % 2, 1)
            for move in puzzle["solution_uci"]:
                board.push_uci(move)
        self.assertEqual(len(groups), 3000)

    def solve(self, revision=0):
        for move in self.puzzle["solution_uci"][::2]:
            body = dict(uci=move, revision=revision, key=str(uuid4()))
            response = self.post("moves", **body)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json(), self.post("moves", **body).json())
            restored = self.client.get(self.url).json()
            self.assertEqual(restored["current_fen"], response.json()["attempt"]["current_fen"])
            revision += 1
        return restored

    def test_resume_replay_and_next(self):
        while len(self.puzzle["solution_uci"]) < 3:
            self.solve()
            self.next()
        self.assertEqual(self.solve()["label"], 1)
        old = self.url
        self.next()
        self.assertNotEqual(old, self.url)

    def test_illegal_move(self):
        self.assertEqual(self.post("moves", uci="a1a1", revision=0).status_code, 422)
        self.assertEqual(self.client.get(self.url).json()["revision"], 0)

    def test_wrong_legal_move_and_conflict(self):
        board = chess.Board(self.puzzle["fen"])
        wrong = next(m.uci() for m in board.legal_moves if m.uci() != self.puzzle["solution_uci"][0])
        self.assertEqual(self.post("moves", uci=wrong, revision=1).status_code, 409)
        result = self.post("moves", uci=wrong, revision=0).json()
        self.assertFalse(result["accepted"])
        self.assertEqual(result["attempt"]["status"], "failed")

    def test_unrecognized_profile(self):
        self.client.headers["X-Profile-Token"] = "unknown"
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_late_move(self):
        past = datetime.now(timezone.utc) - timedelta(seconds=301)
        with transaction() as db:
            db.execute("UPDATE attempts SET started_at=?", (past.isoformat(),))
        self.assertEqual(self.post("moves", uci=self.puzzle["solution_uci"][0], revision=0).status_code, 409)
        self.assertEqual(self.client.get(self.url).json()["status"], "timeout")

    def test_hint_and_label(self):
        first = self.post("hints", revision=0, level=1, key="hint")
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json(), self.post("hints", revision=0, level=1, key="hint").json())
        self.assertEqual(self.client.get(self.url).json()["hint_content"], first.json()["content"])
        self.assertEqual(self.post("hints", revision=1, level=1).status_code, 409)
        solved = self.solve(1)
        self.assertEqual((solved["status"], solved["label"]), ("solved_with_hint", 0))

    def test_no_access_to_another_profile(self):
        with transaction() as db:
            db.execute("INSERT INTO users(id,device_id,display_name,consent,profile_token_hash,created_at) "
                       "VALUES (?,?,'other',0,?,?)", (str(uuid4()), main.DEMO, main.hash_token("other"), main.utc_now()))
        self.client.headers["X-Profile-Token"] = "other"
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.post("hints", revision=0, level=1).status_code, 403)

    def test_assessment(self):
        with transaction() as db:
            db.execute("UPDATE training_sessions SET mode='assessment_pre'")
        self.assertEqual(self.post("hints", revision=0, level=1).status_code, 409)
        self.assertNotIn("feedback", self.solve())

    def test_consent_and_finish(self):
        event = dict(id=str(uuid4()), event_type="focus")
        self.assertEqual(self.post("events", **event).status_code, 403)
        with transaction() as db:
            db.execute("UPDATE users SET consent=1")
            db.execute("UPDATE attempts SET consent_at_start=1")
        self.assertEqual(self.post("events", **event).status_code, 201)
        self.assertEqual(self.post("events", **event).status_code, 201)
        result = self.post("finish", revision=0, reason="abandoned").json()
        self.assertEqual(result["status"], "abandoned")
        with transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM interaction_events WHERE event_type='focus'").fetchone()[0], 1)

    def test_export(self):
        for i in range(3):
            if i:
                self.next()
            self.solve()
        dates = ["2026-01-02T00:00:00Z", "2026-01-03T00:00:00Z", "2026-01-04T00:00:00Z"]
        with self.assertRaises(ValueError):
            export(self.db, self.root / "empty", *dates)
        with transaction() as db:
            uid = str(uuid4())
            db.execute("INSERT INTO users(id,device_id,display_name,consent,created_at) VALUES (?,?,'fixture',1,?)",
                       (uid, main.DEMO, dates[0]))
            db.execute("UPDATE training_sessions SET user_id=?", (uid,))
            features = dict(puzzle_rating=1200, solution_plies=1, theme_fork=1, theme_pin=0,
                            theme_mate=0, prior_count=0, prior_no_hint_rate=0.5, prior_mean_hints=0,
                            prior_median_duration_ms=60000, theme_mastery=0.5)
            for i, row in enumerate(db.execute("SELECT recommendation_id FROM attempts ORDER BY rowid"), 1):
                start = f"2026-01-0{i}T12:00:00Z"
                db.execute("UPDATE recommendations SET created_at=?,feature_snapshot=? WHERE id=?",
                           (start, json.dumps(features), row[0]))
                db.execute("""UPDATE attempts SET started_at=?,ended_at=?,duration_ms=1000,
                    source='real',consent_at_start=1 WHERE recommendation_id=?""",
                           (start, start.replace("00Z", "01Z"), row[0]))
        folder = self.root / "sample"
        export(self.db, folder, *dates)
        path = folder / "attempts.jsonl"
        self.assertTrue(audit(path, 1)["passed"])
        bad = [json.loads(line) for line in path.read_text().splitlines()]
        bad[0].update(duration_ms=301000, ended_at="2026-01-01T12:05:01Z")
        bad[1].update(hint_count=2, status="solved_with_hint", label=0)
        path.write_text("\n".join(map(json.dumps, bad)))
        issues = str(audit(path, 1)["errors"])
        self.assertIn("late result", issues)
        self.assertIn("invalid hints", issues)
        with self.assertRaises(ValueError):
            export(self.db, self.root / "early", *dates[:2], "2026-01-03T12:00:00Z")
        with transaction() as db:
            db.execute("UPDATE users SET consent=0")
        with self.assertRaises(ValueError):
            export(self.db, self.root / "withdrawn", *dates)
