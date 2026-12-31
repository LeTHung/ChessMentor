"""Import a bounded sample from the Lichess CC0 puzzle CSV."""
import argparse
import csv
import io
import itertools
import json
from pathlib import Path
from urllib.request import urlopen
import chess
import zstandard

URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
TARGET = Path(__file__).resolve().parents[2] / "backend/app/puzzles.json"

def puzzles(rows):
    seen = set()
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
        seen.add(group)
        yield dict(id="lichess:" + row["PuzzleId"], fen=fen, themes=themes,
                   rating=rating, solution_uci=line, source_url=row["GameUrl"])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Local CSV.zst instead of downloading")
    args = parser.parse_args()
    with (args.input.open("rb") if args.input else urlopen(URL, timeout=30)) as source:
        with zstandard.ZstdDecompressor().stream_reader(source) as decoded:
            with io.TextIOWrapper(decoded, encoding="utf-8", newline="") as stream:
                sample = list(itertools.islice(puzzles(csv.DictReader(stream)), 100))
    if len(sample) != 100:
        raise SystemExit("Expected 100 distinct valid puzzles")
    with TARGET.open("w", encoding="utf-8", newline="\n") as out:
        json.dump(sample, out, ensure_ascii=False, indent=2)
        out.write("\n")

if __name__ == "__main__":
    main()
