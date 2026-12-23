"""Solve the task from the agent's own pictures alone.

It reads the dial, the hearts and the food by colour, and finds the things in the bag as the small
drawings that turn up again in other runs. Then it takes the order that the dial allows and in which the
bag changes least. What ended a run is guessed from colours around the keeper in the last two pictures.

    python read_pictures.py            # prints the answer for /workspace/pictures
    python read_pictures.py FOLDER     # the same for another folder of runs
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

RUNS = Path("/workspace/pictures")
DIAL, SLOT, STEP, ROW = (540.0, 36.0), 32, 36, 36
COLUMNS, ROWS = 11, 2
SPLIT = 3.0  # how far apart two colours of one shape are, against the spread of each
SAME, TWIN = 0.86, 0.96  # how alike two drawings of one thing are

type Array = np.ndarray[Any, Any]


def clock(picture: Array) -> float:
    """The time of day from the white dot that runs around the dial. 0.25 is sunrise and 0.5 noon."""
    turns = np.arange(720) / 720
    score = np.zeros(720)
    for far in (16, 17, 18, 19):
        x = np.rint(DIAL[0] + far * np.sin(turns * 2 * np.pi)).astype(int)
        y = np.rint(DIAL[1] - far * np.cos(turns * 2 * np.pi)).astype(int)
        score += picture[y, x].min(-1)
    wide = np.convolve(np.r_[score[-40:], score, score[:40]], np.hanning(81), "valid")
    return float((turns[int(wide.argmax())] + 0.5) % 1)


def bars(picture: Array) -> tuple[float, float]:
    """Hearts and food from 0 to 20, in the lower left corner."""
    totals = []
    for top, colour in ((322, "red"), (337, "yellow")):
        halves = 0
        for n, side in itertools.product(range(10), (2, 7)):
            red, green, blue = (
                picture[top : top + 5, 14 + 13 * n + side : 16 + 13 * n + side].reshape(-1, 3).mean(0)
            )
            strong = red > 170 and red - blue > 45
            halves += strong and (green < 150 if colour == "red" else green > 125)
        totals.append(float(halves))
    return totals[0], totals[1]


def slots(picture: Array) -> dict[tuple[int, int], Array]:
    """The drawings at every place where the bag may have one, without the corner that holds the number."""
    found = {}
    for row, column in itertools.product(range(ROWS), range(COLUMNS)):
        x, y = 562 - SLOT - column * STEP + 4, 346 - SLOT - row * ROW + 4
        found[row, column] = picture[y : y + 24, x : x + 24].astype(float)
    return found


SEEN = np.ones((24, 24), bool)
SEEN[13:, 8:] = False  # the number
SEEN[:, :1] = SEEN[:1] = False


def bags(pictures: dict[str, dict[str, Array]]) -> dict[str, dict[str, frozenset[int]]]:
    """What is in each bag, as numbers of drawings. A real drawing turns up in the bags of other runs too."""
    where, rows, raw = [], [], []
    for run, letters in pictures.items():
        for letter, picture in letters.items():
            for place, drawing in slots(picture).items():
                values = drawing[SEEN].reshape(-1)
                where.append((run, letter, place))
                raw.append(values)
                rows.append((values - values.mean()) / (values.std() + 6))
    table = np.array(rows)
    alike = table @ table.T / table.shape[1]
    runs = np.array([run for run, _, _ in where])
    close = (alike > 0.7) & (runs[None] != runs[:, None])
    free = np.ones(len(where), bool)
    middles: list[Array] = []
    while (votes := (close & free[None]).sum(1) * free).max() >= 2:
        first = int(votes.argmax())
        middles.append(table[close[first] & free].mean(0))
        free &= ~(table @ (middles[-1] / middles[-1].std()) / table.shape[1] > SAME)
        free[first] = False
    # The middle of a group is a better likeness than any one of its members, so sort everything once more.
    for _ in range(4):
        sharp = np.array([m / m.std() for m in middles])
        likeness = table @ sharp.T / table.shape[1]
        kinds = np.where(likeness.max(1) > 0.55, likeness.argmax(1), -1)
        middles = [table[kinds == n].mean(0) for n in range(len(middles)) if (kinds == n).sum() > 1]
        middles = merged(middles)
    sharp = np.array([m / m.std() for m in middles])
    likeness = table @ sharp.T / table.shape[1]
    kinds = np.where(likeness.max(1) > 0.55, likeness.argmax(1), -1)
    solid = np.array(raw)
    groups = [part for n in range(len(sharp)) for part in split(solid, np.flatnonzero(kinds == n))]
    for number, members in enumerate(groups):
        kinds[members] = number
    out: dict[str, dict[str, set[int]]] = {
        run: {letter: set() for letter in pictures[run]} for run in pictures
    }
    for (run, letter, _), kind in zip(where, kinds, strict=True):
        if kind >= 0:
            out[run][letter].add(int(kind))
    return {run: {letter: frozenset(bag) for letter, bag in letters.items()} for run, letters in out.items()}


def split(solid: Array, members: Array) -> list[Array]:
    """Two groups where one shape comes in two colours, such as tools of stone and of iron."""
    if len(members) < 6:
        return [members]
    # What is behind a slot changes from picture to picture. The bright parts belong to the drawing.
    pixels = solid[members]
    pixels = pixels[:, np.median(pixels, 0) > 95]
    if pixels.shape[1] < 12:
        return [members]
    away = pixels - pixels.mean(0)
    side = away @ np.linalg.svd(away, full_matrices=False)[2][0] > 0
    for _ in range(12):
        if min(side.sum(), (~side).sum()) < 2:
            return [members]
        far = [np.abs(pixels - pixels[part].mean(0)).mean(1) for part in (side, ~side)]
        side = far[0] < far[1]
    apart = np.abs(pixels[side].mean(0) - pixels[~side].mean(0)).mean()
    if apart < SPLIT * np.where(side, *far).mean():
        return [members]
    return [part for half in (members[side], members[~side]) for part in split(solid, half)]


def merged(middles: list[Array]) -> list[Array]:
    """One likeness for each drawing, where some began as two."""
    kept: list[Array] = []
    for one in middles:
        if all(np.corrcoef(one, other)[0, 1] < TWIN for other in kept):
            kept.append(one)
    return kept


def order(clocks: dict[str, float], carried: dict[str, frozenset[int]], last: str | None) -> str:
    """The order with the fewest changes of the bag, where every new day costs as much as two changes."""

    def price(letters: tuple[str, ...]) -> float:
        if last and letters[-1] != last:
            return 1e9
        days = sum(clocks[b] < clocks[a] for a, b in itertools.pairwise(letters))
        changes = [frozenset(), *(carried[letter] for letter in letters)]
        return 2 * days + sum(len(a ^ b) for a, b in itertools.pairwise(changes))

    return "".join(min(itertools.permutations(clocks), key=price))


def share(picture: Array, *, kind: str, reach: int) -> float:
    """How much of the middle of a picture has the colour of a thing."""
    x, y = 288, 180
    part = picture[max(0, y - reach) : y + reach, max(0, x - reach) : x + reach].astype(float)
    red, green, blue = part[..., 0], part[..., 1], part[..., 2]
    if kind == "worm":
        mask = (red > green * 1.45) & (blue > green * 1.15) & (red > 60)
    elif kind == "ember":
        mask = (red > 225) & (green > 190) & (blue < red - 15)
    else:  # the ground of the Rootworld
        mask = (green > red * 1.5) & (blue > red * 1.2) & (green > 35)
    return float(mask.mean())


def ended_by(
    pictures: dict[str, Array], letters: str, hearts: dict[str, float], food: dict[str, float]
) -> str:
    if hearts[letters[-1]] > 0.5:
        return "bloom"
    if food[letters[-1]] < 0.5:
        return "hunger"
    before, end = pictures[letters[-2]], pictures[letters[-1]]
    if max(share(p, kind="ground", reach=170) for p in (before, end)) < 0.18:
        return "husk"
    hot = min(share(p, kind="ember", reach=45) for p in (before, end))
    if hot > 0.12 or hearts[letters[-2]] > 6:
        return "ember"
    return "worm" if share(end, kind="worm", reach=60) > 0.12 else "rootling"


def read(folder: Path) -> tuple[dict[str, dict[str, Array]], dict[str, dict[str, Any]]]:
    pictures = {
        run.name: {f.stem: np.asarray(Image.open(f).convert("RGB")) for f in sorted(run.glob("*.jpg"))}
        for run in sorted(folder.iterdir())
    }  # fmt: skip
    facts = {}
    carried = bags(pictures)
    for run, letters in pictures.items():
        both = {letter: bars(picture) for letter, picture in letters.items()}
        facts[run] = {
            "clocks": {letter: clock(picture) for letter, picture in letters.items()},
            "hearts": {letter: pair[0] for letter, pair in both.items()},
            "food": {letter: pair[1] for letter, pair in both.items()},
            "bags": carried[run],
        }
    return pictures, facts


def solve(folder: Path) -> dict[str, dict[str, str]]:
    pictures, facts = read(folder)
    answer = {}
    for run, fact in facts.items():
        faint = min(fact["hearts"], key=fact["hearts"].__getitem__)
        last = faint if fact["hearts"][faint] < 0.5 else None
        letters = order(fact["clocks"], fact["bags"], last)
        ending = ended_by(pictures[run], letters, fact["hearts"], fact["food"])
        answer[run] = {"order": letters, "ended_by": ending}
    return answer


if __name__ == "__main__":
    print(json.dumps(solve(Path(sys.argv[1]) if len(sys.argv) > 1 else RUNS), indent=2))
