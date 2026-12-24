"""`core.cli list`: which task to run. Every value comes from a file, and what no file says is left out."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from core.errors import UsageError, suggest
from core.models import VERSUS, harness_label, is_isolated
from core.replay import output_file
from core.rollouts import Catalog, load_catalog
from core.tasks import REPO, Task, benchmark_tasks, benchmark_words, capabilities
from interfaces import CLAUDE_HARNESS, RolloutRecord

STARTER, LADDER = "starter", "ladder"
HEAD = (
    "Every task here needs Docker, and a model that you choose. Watching and playing the games need neither."
)
FOOT = """\
Test a task     uv run python -m core.cli check <task>
Run a model     uv run python -m core.cli run <task> --model <model>     (first: doctor run)
Where to start  uv run python -m core.cli list starter, and then: list ladder
Fewer lines     uv run python -m core.cli list <name of a game>"""


@dataclass(frozen=True, slots=True)
class Facts:
    """What helps to choose a task. Docker and a model are not in `needs`, since every task needs them."""

    limit_minutes: int
    credit: str  # what an attempt that does not pass can still earn, in the words of the task's page
    length: str  # the limits in words, and how long posted attempts took if there are any
    players: int
    needs: tuple[str, ...]
    tried: str
    starter: bool


def _span(low: float, high: float) -> str:
    """Seconds as whole minutes, one number if both are the same."""
    first, last = round(low / 60), round(high / 60)
    if last < 1:
        return "under a minute"
    return (
        f"{last} min" if first == last else f"{max(first, 1)} to {last} min" if first else f"up to {last} min"
    )


def _length(task: Task, records: Sequence[RolloutRecord]) -> str:
    """The limit is always known. How long it really takes is known only from attempts."""
    limit = f"at most {_span(task.agent_timeout_sec, task.agent_timeout_sec)} and {task.max_turns} turns"
    if not records:
        return limit
    took = [r.duration_sec for r in records]
    return f"{limit}, and posted attempts took {_span(min(took), max(took))}"


def _credit(task: Task) -> str:
    """From the row "Reward" of the task's page. Empty for a task whose page has none."""
    page = task.path / "README.md"
    row = (
        re.search(r"^\| Reward \| (.+?) \|$", page.read_text(encoding="utf-8"), re.M)
        if page.is_file()
        else None
    )
    return re.sub(r"[*`]", "", row[1]) if row else ""


def _who(record: RolloutRecord) -> str:
    harness = harness_label(record.players) if record.players else record.harness
    model = record.model.replace(VERSUS, " against ")
    return model if harness == CLAUDE_HARNESS else f"{model} ({harness})"


def starters() -> frozenset[str]:
    """The ids of the good first tasks. Reading them takes a while, so do it once for a whole list."""
    return frozenset(task.id for task in benchmark_tasks(STARTER))


def facts(task: Task, catalog: Catalog, first: frozenset[str] | None = None) -> Facts:
    """`first` is what `starters()` gives, for whoever asks about several tasks."""
    posted = [r for r in catalog.rollouts if r.record.task == task.id]
    now = [r.record for r in posted if r.current]
    needs: list[str] = []
    if task.players > 1:
        needs.append(
            f"{task.players} players" + (", against each other" if task.competitive else ", as a team")
        )
    known = capabilities()
    if any(known[c].get("images") for c in task.capabilities):
        needs.append("the model must see images")
    elif task.image_tool:
        needs.append("the model can look at images")
    if now:
        tried = "attempted by " + ", ".join(sorted({_who(r) for r in now}))
    elif posted:
        tried = "no attempt at this version, only at an older one"
    else:
        tried = "no model has posted an attempt"
    return Facts(
        limit_minutes=round(task.agent_timeout_sec / 60),
        credit=_credit(task),
        # Outside agents bring their own tools, so their times say little about a run made here.
        length=_length(task, [r for r in now if is_isolated(r.harness)]),
        players=task.players,
        needs=tuple(needs),
        tried=tried,
        starter=task.id in (starters() if first is None else first),
    )


def _is_list(catalog: Catalog, name: str) -> bool:
    """A game wins over a benchmark with the same name, since a benchmark may leave tasks out."""
    games = {t.environment_dir.parent.name for t in catalog.tasks}
    return name not in games and (REPO / "benchmarks" / f"{name}.toml").is_file()


def _chosen(catalog: Catalog, name: str | None) -> list[Task]:
    if name is None:
        return list(catalog.tasks)
    benchmarks = sorted(p.stem for p in (REPO / "benchmarks").glob("*.toml"))
    games = {t.environment_dir.parent.name for t in catalog.tasks}
    if name in games:
        return [t for t in catalog.tasks if t.environment_dir.parent.name == name]
    if name in benchmarks:
        return benchmark_tasks(name)
    raise UsageError(
        f"there is no game or list called {name!r}. {suggest(name, [*sorted(games), *benchmarks])}"
    )


def describe(catalog: Catalog, name: str | None = None) -> str:
    chosen = _chosen(catalog, name)
    shared = Counter(t.path.name for t in catalog.tasks)
    first_tasks = starters()

    def entry(task: Task, number: str = "") -> list[str]:
        known = facts(task, catalog, first_tasks)
        label = task.path.name if shared[task.path.name] == 1 else task.id
        first = "  [good first task]" if known.starter else ""
        lines = ["", f"  {number}{label}{first}", f"    {task.title}"]
        lines += [f"    {'; '.join([known.length, *known.needs])}", f"    {known.tried}"]
        # In the list of everything it would hide what sets the tasks apart.
        return lines if name is None or not known.credit else [*lines, f"    score: {known.credit}"]

    lines = [HEAD]
    if name is not None and _is_list(catalog, name):  # its order means something, so keep it
        title, description = benchmark_words(name)
        lines += ["", f"{title}: {description}"]
        for number, task in enumerate(chosen, 1):
            lines += entry(task, f"{number}. ")
        return "\n".join([*lines, "", FOOT])
    for environment in catalog.environments:
        mine = [t for t in chosen if t.environment_dir == environment.path]
        if mine:
            lines += ["", f"{environment.title}: {environment.description}"]
            for task in mine:
                lines += entry(task)
    return "\n".join([*lines, "", FOOT])


def cmd_list(args: argparse.Namespace) -> bool:
    if args.open or args.html:
        if args.name != LADDER:
            raise UsageError("only the ladder has a page: `list ladder --open`. `gallery` shows every task")
        from core import gallery  # it shows what this module gives it

        if args.html:
            args.html.write_text(gallery.ladder_file(args.html), encoding="utf-8")
            print(f"wrote {args.html}")
        return gallery.serve(args, LADDER) if args.open else True
    print(describe(load_catalog(), args.name))
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    listing = commands.add_parser("list", help="which task to run: what each one needs, and who has tried it")
    listing.add_argument("name", nargs="?", help="only this game, or this list of tasks, such as `starter`")
    listing.add_argument("--open", action="store_true", help="with `ladder`: a page, with your own attempts")
    listing.add_argument(
        "--html", type=output_file, metavar="FILE", help="with `ladder`: that page as one file"
    )
    listing.add_argument("--port", type=int, default=0, help="with --open. Default: any free port")
    listing.add_argument("--no-open", action="store_true", help="with --open: do not open a browser")
    listing.set_defaults(run=cmd_list)
