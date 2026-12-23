"""`core.cli list`: which task to run. Every value comes from a file, and what no file says is left out."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from core.errors import UsageError, suggest
from core.models import VERSUS, harness_label, is_isolated
from core.rollouts import Catalog, load_catalog
from core.tasks import REPO, Task, benchmark_tasks, capabilities
from interfaces import CLAUDE_HARNESS, RolloutRecord

STARTER = "starter"
HEAD = (
    "Every task here needs Docker, and a model that you choose. Watching and playing the games need neither."
)
FOOT = """\
Test a task     uv run python -m core.cli check <task>
Run a model     uv run python -m core.cli run <task> --model <model>     (first: doctor run)
Fewer lines     uv run python -m core.cli list starter, or the name of a game"""


@dataclass(frozen=True, slots=True)
class Facts:
    """What helps to choose a task. Docker and a model are not in `needs`, since every task needs them."""

    limit_minutes: int
    length: str  # the limit in words, and how long posted attempts took if there are any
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
    limit = f"at most {_span(task.agent_timeout_sec, task.agent_timeout_sec)}"
    if not records:
        return limit
    took = [r.duration_sec for r in records]
    return f"{limit}, and posted attempts took {_span(min(took), max(took))}"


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
        # Outside agents bring their own tools, so their times say little about a run made here.
        length=_length(task, [r for r in now if is_isolated(r.harness)]),
        players=task.players,
        needs=tuple(needs),
        tried=tried,
        starter=task.id in (starters() if first is None else first),
    )


def _chosen(catalog: Catalog, name: str | None) -> list[Task]:
    if name is None:
        return list(catalog.tasks)
    benchmarks = sorted(p.stem for p in (REPO / "benchmarks").glob("*.toml"))
    games = {t.environment_dir.parent.name for t in catalog.tasks}
    # A game wins over a benchmark with the same name, since a benchmark may leave tasks out.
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
    lines, first_tasks = [HEAD], starters()
    for environment in catalog.environments:
        mine = [t for t in chosen if t.environment_dir == environment.path]
        if not mine:
            continue
        lines += ["", f"{environment.title}: {environment.description}"]
        for task in mine:
            known = facts(task, catalog, first_tasks)
            label = task.path.name if shared[task.path.name] == 1 else task.id
            first = "  [good first task]" if known.starter else ""
            lines += ["", f"  {label}{first}", f"    {task.title}"]
            lines += [f"    {'; '.join([known.length, *known.needs])}", f"    {known.tried}"]
    return "\n".join([*lines, "", FOOT])


def cmd_list(args: argparse.Namespace) -> bool:
    print(describe(load_catalog(), args.name))
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    listing = commands.add_parser("list", help="which task to run: what each one needs, and who has tried it")
    listing.add_argument("name", nargs="?", help="only this game, or this list of tasks, such as `starter`")
    listing.set_defaults(run=cmd_list)
