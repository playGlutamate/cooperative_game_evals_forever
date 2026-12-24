"""One night twice, side by side: the bot as the agent got it, and the repaired one. In the same world.

`python page.py` shows the reference solution in a browser, `python page.py --bot <folder>` your own bot.
It is also the page of an attempt, made from the folder of its rollout.
"""

import argparse
import json
import sys
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
sys.path[:0] = [str(TASK.parents[1] / "environment" / "web"), str(TASK / "task" / "shared")]

from attempt_page import read  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from dusk import DAWN, begin, over  # noqa: E402
from film_page import assemble, pack  # noqa: E402


def load(folder: Path):
    """The `Bot` of a folder. It runs here without a jail, so only use it for bots of your own."""
    scope = {"__name__": "a_bot"}
    file = folder / "bot.py"
    exec(compile(file.read_text(encoding="utf-8"), str(file), "exec"), scope)
    return scope["Bot"]()


def night(seed: int, choose) -> tuple[dict, str]:
    """The film of one night, and how it ended. `choose` gives the next action, or None at the end."""
    game = begin(seed)
    recorder, killer = Recorder(game), ""
    while not over(game):
        action = choose(json.loads(json.dumps(game.observe())))
        if action is None:
            break
        game.step(action["name"], action.get("args"))
        recorder.frame()
        killer = next((e["by"] for e in game.events if e["kind"] == "death"), killer)
    if killer:
        return recorder.film(), f"killed by a {killer} at step {game.step_count}"
    return recorder.film(), "alive at sunrise" if game.step_count >= DAWN else f"stopped at {game.step_count}"


def beside(seed: int, choose, title: str, said: str) -> str:
    """The page. One clock, one button and one camera for both nights, in nights.js."""
    before = night(seed, load(TASK / "task" / "workspace" / "bot").act)
    films = {"Before": before, "After": night(seed, choose)}
    told = [{"name": name, "ending": ending} for name, (_, ending) in films.items()]
    who = "Before: the bot as the task gives it. After: the same night with the bot that was made of it."
    facts = json.dumps({"title": title, "said": f"{said} {who}", "nights": told}).replace("<", "\\u003c")
    tags = [
        f'<script type="text/plain" id="film-{number}">{pack(json.dumps(film).encode())}</script>'
        for number, (film, _) in enumerate(films.values())
    ]
    tags.append(f'<script type="application/json" id="facts-data">{facts}</script>')
    return assemble("\n".join(tags), page_name=str(HERE / "nights.html"))


def page_of(folder: Path, note: str) -> str:
    record, run = read(folder)
    actions = iter(run["actions"])
    verdict = record["verdict"]
    said = f"{'Passed' if verdict['passed'] else 'Not passed'}: {verdict['summary']}. This is the first one."
    return beside(run["seed"], lambda seen: next(actions, None), note, said)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--bot", type=Path, default=TASK / "task/solution/bot", help="a folder with bot.py")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("before_and_after.local.html"))
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    page = beside(args.seed, load(args.bot).act, "Safe till dawn", f"World {args.seed}.")
    args.out.write_text(page, encoding="utf-8")
    print(f"wrote {args.out}")
    if not args.no_open:
        webbrowser.open(args.out.resolve().as_uri())


if __name__ == "__main__":
    main()
