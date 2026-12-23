"""Writes every file that docs/first-game.md shows, under your GitHub name.

uv run python docs/first-game/follow.py <your github name>
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PAGE = REPO / "docs" / "first-game.md"
# A path alone on its line, then the file itself.
FILE = re.compile(r"^`(playtest_environments/[^`]+)`\n\n```\w+\n(.*?)^```$", re.MULTILINE | re.DOTALL)
GITHUB_NAME = re.compile(r"[A-Za-z0-9](?:-?[A-Za-z0-9])+")


def files(name: str) -> dict[str, str]:
    """Path from the root of the repository to contents. The page says `ada`; this says `name`."""

    def sign(text: str) -> str:
        return re.sub(r"\b(ad/)?ada\b", lambda m: f"{name.lower()[:2]}/{name}" if m[1] else name, text)

    page = PAGE.read_text(encoding="utf-8")
    return {sign(path): sign(contents) for path, contents in FILE.findall(page)}


def write(name: str, root: Path) -> list[Path]:
    """Writes nothing at all if any of the files is already there."""
    wanted = {root / path: contents for path, contents in files(name).items()}
    if taken := [path for path in wanted if path.exists()]:
        raise FileExistsError(f"{taken[0].relative_to(root)} is already there, so nothing was written")
    for path, contents in wanted.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
    return list(wanted)


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the files of docs/first-game.md.")
    parser.add_argument("name", help="your GitHub name")
    name = parser.parse_args().name
    if not GITHUB_NAME.fullmatch(name):
        parser.error(f"{name!r} is not a GitHub name")
    try:
        written = write(name, REPO)
    except FileExistsError as error:
        print(error, file=sys.stderr)
        return 1
    for path in written:
        print(path.relative_to(REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
