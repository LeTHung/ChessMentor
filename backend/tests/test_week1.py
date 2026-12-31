"""Local demo tests: python -m unittest discover -s backend/tests."""
from datetime import datetime, timedelta, timezone
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import chess
from fastapi import HTTPException
from backend.app import main as api


class TrainingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = patch.object(api, "DB_PATH", Path(tmp.name) / "demo.sqlite")
        db.start()
        self.addCleanup(db.stop)

    def test_catalog(self):
        groups = set()
        for puzzle in api.CATALOG:
            board = chess.Board(puzzle["fen"])
            self.assertTrue(board.is_valid())
            groups.add(tuple(board.fen().split()[:4]))
            self.assertEqual(len(puzzle["solution_uci"]) % 2, 1)
            for move in puzzle["solution_uci"]:
                board.push_uci(move)
        self.assertEqual(len(groups), 100)

    def test_resume_replay_and_next(self):
        sample = next(p for p in api.CATALOG if len(p["solution_uci"]) >= 3)
        with patch.object(api, "CATALOG", [sample]):
            turn = api.next_puzzle()
        self.assertNotIn("solution_uci", turn["puzzle"])
        for uci in sample["solution_uci"][::2]:
            move = api.Move(uci=uci, revision=turn["revision"])
            result = api.submit(turn["id"], move)
            self.assertEqual(api.submit(turn["id"], move), result)
            turn = result["attempt"]
            self.assertEqual(api.current(), turn)
        self.assertEqual(turn["status"], "solved_no_hint")
        self.assertNotEqual(api.next_puzzle()["id"], turn["id"])

    def test_illegal_move(self):
        turn = api.next_puzzle()
        with self.assertRaises(HTTPException) as exc:
            api.submit(turn["id"], api.Move(uci="a1a1", revision=0))
        self.assertEqual(exc.exception.status_code, 422)
        self.assertEqual(api.current(), turn)

    def test_late_move(self):
        turn = api.next_puzzle()
        past = datetime.now(timezone.utc) - timedelta(seconds=301)
        with api.transaction() as db:
            db.execute("UPDATE attempts SET started_at=?", (past.isoformat(),))
        uci = api.PUZZLES[turn["puzzle_id"]]["solution_uci"][0]
        late = api.submit(turn["id"], api.Move(uci=uci, revision=0))
        self.assertEqual(late["attempt"]["status"], "timeout")
        self.assertEqual(api.current(), late["attempt"])
        self.assertNotEqual(api.next_puzzle()["id"], turn["id"])
