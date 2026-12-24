"""Copies the records that the "Is it fun?" trailer shows into out/fun/, and makes films of the runs.

    uv run python design/video/src/fun/gather.py --run haiku_1=RUN_FOLDER --diff COMMIT --pull NUMBER
    uv run python design/video/src/fun/gather.py --list haiku_1  # words and felt, with frame numbers

It copies and never writes a word of its own. story.js compares what the film says with these copies.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "out" / "fun"
ROOT = Path(__file__).resolve().parents[4]
GAME = ROOT / "playtest_environments/pl/playglutamate/deeproot/environment"
KEEP = ("transcript.jsonl", "taste.json", "improvements.json", "report.json")
SAID = ("reflection", "thinking", "said", "feel")


def read(*command: str) -> str:
    return subprocess.run(command, cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout


def gather(name: str, run: Path) -> None:
    place = OUT / "data" / name
    place.mkdir(parents=True, exist_ok=True)
    for file in KEEP:
        if (run / file).exists():
            shutil.copy(run / file, place / file)
    film = OUT / f"{name}.json"
    maker = GAME / "web/playtest_film.py"
    subprocess.run([sys.executable, str(maker), str(run), "--film", str(film)], check=True)
    print(f"{name}: {run.name}")


def listing(name: str) -> None:
    place = OUT / "data" / name
    felt: dict[int, list[str]] = {}
    if (place / "taste.json").exists():
        moments = json.loads((place / "taste.json").read_text(encoding="utf-8"))["moments"]
        for i, one in enumerate(moments):
            words = f"#{i} {one['emotion']} {one['strength']}: {one['quote']!r} <- {one['cause']}"
            felt.setdefault(one["action"], []).append(words)
    for text in (place / "transcript.jsonl").read_text(encoding="utf-8").splitlines():
        line = json.loads(text)
        if line["type"] == "step":
            order = line.get("state") or {}
            start = order.get("from", 0)
            end = start + len(order.get("actions", ()))
            print(f"{line['step']:3} frames {start}-{end} {line['action']} {line['arguments']}")
            print(f"      | {line['text'][:110]!r}")
            for words in felt.get(line["step"], ()):
                print(f"      {words}")
        elif line["type"] in SAID:
            print(f"      ({line['type']}) {line.get('text') or line.get('note')}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", default=[], metavar="NAME=FOLDER")
    parser.add_argument("--list", metavar="NAME")
    parser.add_argument("--diff", metavar="COMMIT", help="the commit that changed the game")
    parser.add_argument("--file", action="append", default=[], help="with --diff: only these files")
    parser.add_argument("--pull", type=int, help="the merged pull request, read with gh")
    args = parser.parse_args()
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    for pair in args.run:
        name, _, folder = pair.partition("=")
        gather(name, Path(folder))
    if args.diff:
        patch = read("git", "show", args.diff, "--", *args.file)
        (OUT / "data/landed.diff").write_text(patch, encoding="utf-8")
    if args.pull:
        path = f"repos/playGlutamate/cooperative_game_evals_forever/pulls/{args.pull}"
        found = read("gh", "api", path, "--jq", "{number, title, mergedAt: .merged_at}")
        (OUT / "data/pull.json").write_text(found, encoding="utf-8")
    if args.list:
        listing(args.list)


if __name__ == "__main__":
    main()
