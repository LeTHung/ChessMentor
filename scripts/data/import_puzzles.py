"""Import a validated sample from the Lichess CC0 puzzle CSV."""
import argparse
import csv
import io
import hashlib
from datetime import datetime, timezone
from collections import Counter
import json
from pathlib import Path
from urllib.request import urlopen
import chess
import zstandard

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
BACKEND_APP = Path(__file__).resolve().parents[2] / "backend/app"
TARGET = BACKEND_APP / "puzzles.json"
ASSESSMENT_TARGET = BACKEND_APP / "assessment_sets.json"
THEMES = ("fork", "pin", "mate")


def build_assessment_sets(sample):
    """Select 24 matched puzzles: Form A (4 fork, 4 pin, 4 mate) and Form B (4 fork, 4 pin, 4 mate)."""
    used_ids = set()
    used_groups = set()
    form_a = []
    form_b = []

    for theme in THEMES:
        candidates = [
            p for p in sample
            if theme in p["themes"]
            and p["id"] not in used_ids
            and p["position_group"] not in used_groups
        ]
        # Prefer single-theme puzzles closest to median rating ~1300
        candidates.sort(key=lambda p: (len(p["themes"]), abs(p["rating"] - 1300), p["id"]))
        selected = candidates[:8]
        if len(selected) < 8:
            raise ValueError(f"Not enough distinct puzzles for assessment theme '{theme}': found {len(selected)}, need 8")
        # Alternate pairs sorted by rating and solution length so Form A and B match closely
        selected.sort(key=lambda p: (p["rating"], len(p["solution_uci"]), p["id"]))
        for idx, p in enumerate(selected):
            used_ids.add(p["id"])
            used_groups.add(p["position_group"])
            entry = {
                "form_code": "A" if idx % 2 == 0 else "B",
                "puzzle_id": p["id"],
                "primary_theme": theme,
                "rating": int(p["rating"]),
                "solution_plies": len(p["solution_uci"]),
            }
            if entry["form_code"] == "A":
                form_a.append(entry)
            else:
                form_b.append(entry)

    for form in (form_a, form_b):
        for order, item in enumerate(form, 1):
            item["position_order"] = order

    mean_a = sum(x["rating"] for x in form_a) / len(form_a)
    mean_b = sum(x["rating"] for x in form_b) / len(form_b)
    plies_a = sum(x["solution_plies"] for x in form_a) / len(form_a)
    plies_b = sum(x["solution_plies"] for x in form_b) / len(form_b)
    return {
        "A": form_a,
        "B": form_b,
        "summary": {
            "count_A": len(form_a),
            "count_B": len(form_b),
            "mean_rating_A": round(mean_a, 1),
            "mean_rating_B": round(mean_b, 1),
            "rating_diff": round(abs(mean_a - mean_b), 1),
            "mean_plies_A": round(plies_a, 2),
            "mean_plies_B": round(plies_b, 2),
        },
    }


def write_assessment_sets(sample):
    assessment = build_assessment_sets(sample)
    content = json.dumps(assessment, ensure_ascii=False, indent=2) + "\n"
    ASSESSMENT_TARGET.write_bytes(content.encode("utf-8"))
    return assessment

def puzzles(rows):
    seen, ids, positions, games = set(), set(), set(), set()
    for row in rows:
        themes = sorted(set(row["Themes"].split()) & {"fork", "pin", "mate"})
        if not themes:
            continue
        try:
            board = chess.Board(row["FEN"])
            if not board.is_valid():
                continue
            setup, *line = row["Moves"].split()
            board.push_uci(setup)
            fen = board.fen()
            group = " ".join(fen.split()[:4])
            if group in seen or not line or len(line) % 2 == 0:
                continue
            for move in line:
                board.push_uci(move)
            rating = int(row["Rating"])
        except ValueError:
            continue
        game = row["GameUrl"].split("#")[0]
        position = tuple(fen.split()[:2])
        if position in positions or game in games or row["PuzzleId"] in ids:
            continue
        ids.add(row["PuzzleId"])
        positions.add(position)
        games.add(game)
        seen.add(group)
        yield dict(id="lichess:" + row["PuzzleId"], fen=fen, position_group=group, themes=themes,
                   rating=rating, solution_uci=line, source_url=row["GameUrl"])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local CSV.zst instead of downloading")
    parser.add_argument("--count", type=int, default=3000)
    parser.add_argument("--assessment-only", action="store_true",
                        help="Build matched Form A/B assessment sets from existing puzzles.json")
    args = parser.parse_args()
    if args.assessment_only:
        if not TARGET.exists():
            raise SystemExit(f"Missing catalog: {TARGET}")
        sample = json.loads(TARGET.read_text(encoding="utf-8"))
        assessment = write_assessment_sets(sample)
        print(f"Assessment sets saved to {ASSESSMENT_TARGET}: {assessment['summary']}")
        return
    if args.count < 1:
        parser.error("count must be positive")
    counts, sample = Counter(), []
    themes = ("fork", "pin", "mate")
    quota = {t: len(range(i, args.count, 3)) for i, t in enumerate(themes)}
    with (args.input.open("rb") if args.input else urlopen(URL, timeout=45)) as source:
        origin = "local CSV" if args.input else source.url
        with zstandard.ZstdDecompressor().stream_reader(source) as decoded:
            with io.TextIOWrapper(decoded, encoding="utf-8", newline="") as stream:
                rows = csv.DictReader(stream)
                header = rows.fieldnames
                for puzzle in puzzles(rows):
                    available = [t for t in puzzle["themes"] if counts[t] < quota[t]]
                    if not available:
                        continue
                    counts[min(available, key=counts.get)] += 1
                    sample.append(puzzle)
                    if len(sample) == args.count:
                        break
    if len(sample) != args.count:
        raise SystemExit("Not enough unique puzzles for each topic")
    content = "[\n" + ",\n".join(json.dumps(p) for p in sample) + "\n]\n"
    TARGET.write_bytes(content.encode("utf-8"))
    manifest = dict(origin=origin, license="CC0", header=header,
                    imported_at=datetime.now(timezone.utc).isoformat(),
                    catalog_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    primary_counts=counts, count=len(sample))
    TARGET.with_suffix(".manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    assessment = write_assessment_sets(sample)
    print(f"Assessment sets saved to {ASSESSMENT_TARGET}: {assessment['summary']}")


if __name__ == "__main__":
    main()
