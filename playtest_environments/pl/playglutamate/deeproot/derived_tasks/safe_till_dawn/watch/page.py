"""One night twice, side by side: the bot as the agent got it, and the repaired one. In the same world.

`python page.py` shows the reference solution in a browser, `python page.py --bot <folder>` your own bot.
It is also the page of an attempt, made from the folder of its rollout.
"""

import argparse
import html
import json
import sys
import webbrowser
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TASK.parents[1] / "environment" / "web"), str(TASK / "task" / "shared")]

from attempt_page import read  # noqa: E402
from deeproot.film import Recorder  # noqa: E402
from dusk import DAWN, begin, over  # noqa: E402
from film_page import build_page  # noqa: E402

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{note}</title><style>
body {{ margin: 0; background: #17112a; color: #f4eefc; font: 16px/1.4 system-ui, sans-serif }}
header {{ padding: 14px 18px 4px }} h1 {{ margin: 0; font-size: 22px }} p {{ margin: 4px 0 }}
main {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; padding: 10px }}
h2 {{ margin: 0 0 6px 6px; font-size: 16px }} b {{ color: #ffcf70 }}
iframe {{ width: 100%; height: calc(100vh - 150px); min-height: 380px; border: 0; border-radius: 8px }}
@media (max-width: 800px) {{ main {{ grid-template-columns: 1fr }} iframe {{ height: 70vh }} }}
</style></head><body><header><h1>{note}</h1><p>{said}</p></header><main>
<section><h2>Before: <b>{before}</b></h2><iframe title="Before" srcdoc="{first}"></iframe></section>
<section><h2>After: <b>{after}</b></h2><iframe title="After" srcdoc="{second}"></iframe></section>
</main></body></html>
"""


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


def beside(seed: int, choose, note: str, said: str) -> str:
    first, before = night(seed, load(TASK / "task" / "workspace" / "bot").act)
    second, after = night(seed, choose)
    films = [build_page(json.dumps(film).encode(), "One night in Deeproot") for film in (first, second)]
    texts = {"note": note, "said": said, "before": before, "after": after}
    pages = dict(zip(("first", "second"), films, strict=True))
    return PAGE.format(**{name: html.escape(text) for name, text in (texts | pages).items()})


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
    page = beside(
        args.seed, load(args.bot).act, "Safe till dawn", f"World {args.seed}, the same night twice."
    )
    args.out.write_text(page, encoding="utf-8")
    print(f"wrote {args.out}")
    if not args.no_open:
        webbrowser.open(args.out.resolve().as_uri())


if __name__ == "__main__":
    main()
