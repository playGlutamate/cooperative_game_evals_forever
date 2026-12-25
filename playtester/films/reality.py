"""Did the verdicts foretell what real viewers did? Counting only, once a caller has their numbers.

The results are a CSV file with a column `film`, which holds its file name or the start of its sha256, and
one column or more of numbers, such as `views`, `watched_share` or `likes_per_view`.
"""

from __future__ import annotations

import csv
import math
import statistics
from collections.abc import Sequence
from pathlib import Path

from playtester.agents.interface import JsonObject, UsageError
from playtester.films.asking import read_json
from playtester.films.compare import FILMS, PREFERENCE_FILE
from playtester.films.critic import REVIEW_FILE
from playtester.films.views import PREFERENCE_SCHEMA, REVIEW_SCHEMA

ENOUGH = 10  # films or pairs, below which we say that nothing can be said. A choice of ours
LEAST_SHA = 8
CAREFUL = (
    "A film also does well because of its day, its title or its sound, and pairs that share a film are not "
    "independent. Compare films that were posted in the same way and are equally old."
)

Results = dict[str, dict[str, float]]


def load_results(path: Path) -> Results:
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise UsageError(f"the results in {path} cannot be read: {error}") from None
    found: Results = {}
    for number, row in enumerate(rows, 2):
        film = (row.pop("film", None) or "").strip()
        if not film:
            raise UsageError(f"{path}, line {number}: the column `film` is missing or empty")
        if film in found:
            raise UsageError(f"{path}, line {number}: {film} is there twice")
        found[film] = {}
        for name, value in row.items():
            if not isinstance(name, str) or not isinstance(value, str) or not value.strip():
                continue  # not known yet
            try:
                found[film][name.strip()] = _finite(value)
            except ValueError:
                raise UsageError(f"{path}, line {number}: `{name}` is not a number: {value!r}") from None
    if not found:
        raise UsageError(f"{path} holds no films")
    return found


def _finite(text: str) -> float:
    if not math.isfinite(value := float(text)):
        raise ValueError
    return value


def verdict_files(paths: Sequence[Path]) -> list[Path]:
    """Files as they are named, and all that lie anywhere in the folders."""
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found += sorted(p for name in (REVIEW_FILE, PREFERENCE_FILE) for p in path.rglob(name))
        elif path.is_file():
            found.append(path)
        else:
            raise UsageError(f"there is no {path}")
    if not found:
        raise UsageError(
            "there are no verdicts here", f"a folder must hold a {REVIEW_FILE} or a {PREFERENCE_FILE}"
        )
    return list(dict.fromkeys(p.resolve() for p in found))


def _real(film: JsonObject, results: Results, measure: str) -> float | None:
    sha, name = film["sha256"], film["name"]
    own = [row for key, row in results.items() if len(key) >= LEAST_SHA and sha.startswith(key.lower())]
    row = own[0] if own else results.get(name)
    return row.get(measure) if row else None


def by_chance(right: int, of: int) -> float:
    """How often a thrown coin is at least this far from half, in either direction."""
    far = abs(right - of / 2)
    return min(1.0, sum(math.comb(of, k) for k in range(of + 1) if abs(k - of / 2) >= far) / 2**of)


def _ranks(numbers: Sequence[float]) -> list[float]:
    """1 is the smallest, and equal ones share the middle of their places."""
    return [sum(n < x for n in numbers) + (numbers.count(x) + 1) / 2 for x in numbers]


def rank_agreement(ours: Sequence[float], real: Sequence[float]) -> float | None:
    """Spearman's rho: 1 is the same order, 0 none, -1 the opposite. None if one side is all the same."""
    if len(ours) < 3 or len(set(ours)) < 2 or len(set(real)) < 2:
        return None
    return round(statistics.correlation(_ranks(ours), _ranks(real)), 2)


def compare_with(files: Sequence[Path], results: Results, measure: str) -> JsonObject:
    if not any(measure in row for row in results.values()):
        known = sorted({name for row in results.values() for name in row})
        raise UsageError(
            f"the results have no numbers for {measure!r}", f"there are: {', '.join(known) or 'none'}"
        )
    pairs: dict[str, list[int]] = {}  # question: right, wrong, no winner
    films: dict[str, list[tuple[float, float]]] = {}
    unknown, examples, same = 0, 0, 0
    prints = set()
    for file in files:
        made = read_json(file)
        schema = made.get("schema") if isinstance(made, dict) else None
        if schema not in (REVIEW_SCHEMA, PREFERENCE_SCHEMA):
            raise UsageError(f"{file} is no verdict about films")
        if made.get("example"):
            examples += 1  # Made up to show the form. It says nothing about any film.
            continue
        if made.get("same_film"):
            same += 1
            continue
        try:
            if schema == PREFERENCE_SCHEMA:
                one, two = (_real(made["films"][name], results, measure) for name in FILMS)
                if one is None or two is None or one == two:
                    unknown += 1
                    continue
                better = FILMS[two > one]
                for name, asked in made["together"]["questions"].items():
                    place = 2 if asked["winner"] is None else int(asked["winner"] != better)
                    pairs.setdefault(name, [0, 0, 0])[place] += 1
            else:
                if (real := _real(made["film"], results, measure)) is None:
                    unknown += 1
                    continue
                all_of = made["together"]
                films.setdefault("stayed", []).append((1 - all_of["swiped"] / all_of["viewers"], real))
                for name, scored in all_of["scores"].items():
                    if scored["mean"] is not None:
                        films.setdefault(name, []).append((scored["mean"], real))
            prints.add((schema, made["fingerprint"], made["how"]))
        except (KeyError, TypeError, ZeroDivisionError) as error:
            raise UsageError(f"{file} is damaged: {error!r}") from None
    return {
        "measure": measure,
        "pairs": {
            name: {
                "right": right,
                "of": right + wrong,
                "no_winner": none,
                "chance": round(by_chance(right, right + wrong), 3) if right + wrong else None,
                "enough": right + wrong >= ENOUGH,
            }
            for name, (right, wrong, none) in pairs.items()
        },
        "films": {
            name: {
                "rho": rank_agreement([a for a, _ in both], [b for _, b in both]),
                "of": len(both),
                "enough": len(both) >= ENOUGH,
            }
            for name, both in films.items()
        },
        "without_results": unknown,
        "examples_left_out": examples,
        "same_film_left_out": same,
        "asked_differently": len(prints) > len({schema for schema, _, _ in prints}),
        "note": CAREFUL,
    }


def overview(found: JsonObject) -> str:
    lines = [f"Held against real `{found['measure']}`"]
    if found["pairs"]:
        lines += ["", "Which of two films did better. A coin is right half of the time."]
        for name, one in found["pairs"].items():
            chance = (
                "" if one["chance"] is None else f"  a coin gets this far from half in {one['chance']:.0%}"
            )
            few = "" if one["enough"] else "  TOO FEW"
            lines.append(
                f"  {name:<12}right {one['right']} of {one['of']}, no winner {one['no_winner']}{chance}{few}"
            )
    if found["films"]:
        lines += ["", "Scores and the real order. 1 is the same order, 0 none, -1 the opposite."]
        for name, one in found["films"].items():
            rho = "cannot be said" if one["rho"] is None else f"{one['rho']:+.2f}"
            few = "" if one["enough"] else "  TOO FEW"
            lines.append(f"  {name:<12}{rho} over {one['of']} films{few}")
    lines.append("")
    if any(not one["enough"] for part in ("pairs", "films") for one in found[part].values()):
        lines.append(f"TOO FEW: under {ENOUGH}, nothing can be said, whatever the number looks like.")
    if found["without_results"]:
        lines.append(
            f"{found['without_results']} verdicts left out: no different real numbers for their films."
        )
    if found["examples_left_out"]:
        lines.append(f"{found['examples_left_out']} examples left out.")
    if found["same_film_left_out"]:
        lines.append(f"{found['same_film_left_out']} comparisons of a film with itself left out.")
    if found["asked_differently"]:
        lines.append("These verdicts were not all asked in the same way (`fingerprint` or `how` differs).")
    if not (found["pairs"] or found["films"]):
        lines.append("Nothing to compare yet.")
    return "\n".join([*lines, found["note"]])
