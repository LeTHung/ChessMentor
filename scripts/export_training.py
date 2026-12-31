"""Export a private snapshot from the integrated ChessMentor SQLite database."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from uuid import UUID

from scripts.audit_dataset import audit, timestamp

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
SELECT a.id attempt_id,s.user_id,a.puzzle_id,p.position_group,a.status,a.label,
       a.source,a.started_at,a.ended_at,a.duration_ms,a.hint_count,a.consent_at_start,
       r.created_at features_as_of,r.feature_snapshot,u.consent,s.mode
FROM attempts a JOIN training_sessions s ON a.session_id=s.id
JOIN users u ON u.id=s.user_id JOIN puzzles p ON p.id=a.puzzle_id
JOIN recommendations r ON r.id=a.recommendation_id AND r.puzzle_id=a.puzzle_id
 AND r.session_id=s.id
WHERE a.source='real'
ORDER BY julianday(a.started_at),a.started_at,a.id
"""


def export(db_path, folder, validation, test, cutoff):
    bounds = [timestamp(x) for x in (validation, test, cutoff)]
    if not bounds[0] < bounds[1] < bounds[2]:
        raise ValueError("Expected validation < test < cutoff")
    seen, groups, skipped = set(), {}, Counter()
    records = []
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for raw in db.execute(QUERY):
            row = dict(raw)
            pair = (row["user_id"], row["position_group"])
            if pair in seen:
                skipped["repeat"] += 1
                continue
            seen.add(pair)
            if row.pop("mode") != "practice" or not row.pop("consent_at_start") or not row["consent"]:
                skipped["excluded"] += 1
                continue
            if not row["ended_at"] or timestamp(row["ended_at"]) > bounds[2]:
                skipped["not_finished_at_cutoff"] += 1
                continue
            UUID(row["user_id"])
            row["consent"] = True
            start = timestamp(row["started_at"])
            split = "train" if start < bounds[0] else "validation" if start < bounds[1] else "test"
            if groups.setdefault(row["position_group"], split) != split:
                skipped["cross_split"] += 1
                continue
            row["split"] = split
            row["features"] = json.loads(row.pop("feature_snapshot"))
            records.append(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True))
    if not records:
        raise ValueError("No eligible real attempts")
    folder.mkdir(parents=True, exist_ok=False)
    path = folder / "attempts.jsonl"
    path.write_text("\n".join(records) + "\n", encoding="utf8", newline="\n")
    result = audit(path, 0)
    if not result["passed"]:
        path.unlink()
        folder.rmdir()
        raise ValueError(result["errors"][:5])
    manifest = dict(dataset_version=folder.name, validation_at=validation, test_at=test,
                    cutoff_at=cutoff, counts=result["valid_counts"], skipped=dict(skipped),
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("version")
    for name in ("validation", "test", "cutoff"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if not args.version.replace("-", "").replace("_", "").isalnum():
        parser.error("Invalid version")
    print(export(args.database, ROOT / "data/private" / args.version,
                 args.validation, args.test, args.cutoff))
