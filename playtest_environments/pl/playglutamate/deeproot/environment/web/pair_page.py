"""Two bots in one world: the pair that talks and the pair that does not, and how often each kind wins.

`core.cli replay deeproot --pair` calls `recorded_page()`.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

WEB = Path(__file__).resolve().parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from film_page import assemble, pack, read_film  # noqa: E402
from recorded_runs import check_films, play_again  # noqa: E402

# The names in `reference_bot/pair.py`, the best first.
KINDS = {
    "agreeing": "Meet, call and hand over",
    "silent": "Fixed parts, no words",
    "guessing": "Toss a coin for who holds",
    "knowing": "Know the rules, ignore each other",
}
RUNS = {
    "agreeing": ("They talk", "One holds the root and calls, the other strikes"),
    "knowing": ("They ignore each other", "Each does what it thinks best"),
}


def build_pair_page(films: dict[str, bytes], comparison: dict[str, Any]) -> str:
    seed = check_films(films)
    games = {row["games"] for row in comparison["pairs"].values()}
    if len(games) != 1:
        raise ValueError("every kind of pair must have played the same number of worlds")
    first, last = comparison["seeds"]
    if first <= seed <= last:
        raise ValueError("the page says that the films are not from the worlds of the comparison")
    runs = []
    for key, (title, about) in RUNS.items():
        film = read_film(films[key])
        if film.get("player_count") != 2:
            raise ValueError(f"the {key} film does not show two players")
        result = film["result"]
        runs.append({"key": key, "title": title, "about": about,
                     "status": result["status"], "steps": result["steps"]})  # fmt: skip
    told = {
        "seed": seed,
        "runs": runs,
        "games": games.pop(),
        "seeds": [first, last],
        "kinds": [{"title": title, "wins": comparison["pairs"][key]["wins"]} for key, title in KINDS.items()],
    }
    tags = [f'<script type="text/plain" id="film-{key}">{pack(films[key])}</script>' for key in RUNS]
    facts = json.dumps(told).replace("<", "\\u003c")
    return assemble(
        "\n".join([*tags, f'<script type="application/json" id="pairs">{facts}</script>'])
    ).replace("<title>Deeproot film<", "<title>Deeproot: two bots, one worm<", 1)


def recorded_page() -> str:
    """The two recorded runs of one world, played again, with the counts of the comparison."""
    training = WEB.parent.parent / "reference_bot" / "training" / "pair"
    with tempfile.TemporaryDirectory() as folder:
        films = {key: play_again(f"pair_{key}", Path(folder)) for key in RUNS}
    return build_pair_page(films, json.loads((training / "comparison.json").read_text(encoding="utf-8")))
