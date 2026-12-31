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
TARGET = Path(__file__).resolve().parents[2] / "backend/app/puzzles.json"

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
    args = parser.parse_args()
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
    TARGET.write_bytes(content.encode())
    manifest = dict(origin=origin, license="CC0", header=header,
                    imported_at=datetime.now(timezone.utc).isoformat(),
                    catalog_sha256=hashlib.sha256(content.encode()).hexdigest(),
                    primary_counts=counts, count=len(sample))
    TARGET.with_suffix(".manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
