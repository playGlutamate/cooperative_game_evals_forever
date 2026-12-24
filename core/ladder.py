"""The ladder as a page: seven steps from one small repair to a bot that wins a whole game.

It shows what each step asks, what the reader's own attempts in `runs/` achieved there, and what to do next.
Attempts that are posted in the repository are counted apart. Nothing is shown that is not in a record.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from core import films, replay, seal
from core.doctor import CLI
from core.listing import facts
from core.models import OPENAI_HARNESS, is_isolated
from core.rollouts import BAD_DATA, Catalog, load_record
from core.tasks import Task, benchmark_tasks
from interfaces import CLAUDE_HARNESS, RolloutRecord
from interfaces.serialization import JsonObject

LADDER = "ladder"


@dataclass(frozen=True, slots=True)
class Own:
    """An attempt made on this machine. `current` is false when the task has changed since."""

    record: RolloutRecord
    folder: Path
    current: bool
    watchable: bool

    @property
    def merit(self) -> tuple[bool, float, str]:
        return self.record.verdict.passed, self.record.verdict.reward, self.record.started_at


@dataclass(slots=True)
class Step:
    task: Task
    own: list[Own] = field(default_factory=list)  # the newest first

    @property
    def counted(self) -> list[Own]:
        return [one for one in self.own if one.current]

    @property
    def best(self) -> Own | None:
        return max(self.counted, key=lambda one: one.merit, default=None)


def own_attempts(steps: Sequence[Task]) -> dict[str, list[Own]]:
    """The attempts in `runs/`, the newest first. A folder that cannot be read hides nothing else."""
    found: dict[str, list[Own]] = {task.id: [] for task in steps}
    hashes = {task.id: task.hash() for task in steps}
    by_id = {task.id: task for task in steps}
    for file in replay.OWN_RUNS.glob("*/rollout/rollout.json"):
        try:
            record = load_record(file.parent)
        except BAD_DATA:
            continue
        if task := by_id.get(record.task):
            current = record.task_hash == hashes[task.id] and seal.is_current(
                task, record.environment_version
            )
            watchable = record.has_replay or films.watcher(task) is not None
            found[task.id].append(Own(record, file.parent, current, watchable))
    for mine in found.values():
        mine.sort(key=lambda one: one.record.started_at, reverse=True)
    return found


def typed(record: RolloutRecord) -> str:
    """The model as it is written after `--model`, or a place to fill in for one that we cannot start."""
    if len(record.players) != 1 or not is_isolated(record.harness):
        return "<model>"
    [player] = record.players
    name = player.requested or player.model
    return {CLAUDE_HARNESS: name, OPENAI_HARNESS: f"openai:{name}"}.get(player.harness, "<model>")


def _run(task: Task, model: str = "<model>") -> str:
    return f"{CLI} run {task.path.name} --model {model}"


def advice(steps: Sequence[Step]) -> JsonObject:
    """The step to take next, by the rule in docs/models.md: up after a pass, down when it gets nowhere."""
    tried = [(one, number) for number, step in enumerate(steps) for one in step.counted]
    if not tried:
        return {"step": 0, "words": "Begin with step 1.", "command": _run(steps[0].task)}
    last, at = max(tried, key=lambda pair: pair[0].record.started_at)
    model, name = typed(last.record), last.record.model

    def passed(number: int) -> bool:
        return any(
            one.record.verdict.passed
            and one.record.model == name
            and one.record.harness == last.record.harness
            for one in steps[number].counted
        )

    if last.record.verdict.passed:
        left = [n for n in range(at + 1, len(steps)) if not passed(n)]
        if not left:
            words = f"{name} passed the last step. There is no higher one here yet."
            return {"step": at, "words": words, "command": f"{CLI} list"}
        words = f"{name} passed step {at + 1}. Next: step {left[0] + 1}."
        return {"step": left[0], "words": words, "command": _run(steps[left[0]].task, model)}
    if last.record.verdict.reward == 0 and at and not passed(at - 1):
        words = f"{name} got nowhere on step {at + 1}. Go one down, to step {at}."
        return {"step": at - 1, "words": words, "command": _run(steps[at - 1].task, model)}
    words = f"{name} did not pass step {at + 1} yet. Try it again."
    return {"step": at, "words": words, "command": _run(steps[at].task, model)}


def _row(task: Task, name: str) -> str:
    """A row of the table on the task's page, without its Markdown."""
    page = task.path / "README.md"
    text = page.read_text(encoding="utf-8") if page.is_file() else ""
    row = re.search(rf"^\| {name} \| (.+?) \|$", text, re.M)
    return re.sub(r"[*`]", "", row[1]) if row else ""


def _own(one: Own) -> JsonObject:
    record = one.record
    return {
        "run": record.run_id,
        "model": record.model,
        "when": record.started_at[:10],
        "minutes": round(record.duration_sec / 60),
        "passed": record.verdict.passed,
        "summary": record.verdict.summary,
        "score": record.verdict.reward,
        "current": one.current,
        "watch": f"{CLI} replay runs/{one.folder.parent.name}/rollout" if one.watchable else "",
    }


def told(catalog: Catalog) -> JsonObject:
    """Everything that the page shows, as values."""
    chosen = benchmark_tasks(LADDER)
    mine = own_attempts(chosen)
    steps = [Step(task, mine[task.id]) for task in chosen]
    shown: list[JsonObject] = []
    posted = 0
    for step in steps:
        known, task = facts(step.task, catalog, frozenset()), step.task
        here = [r for r in catalog.rollouts if r.record.task == task.id and r.current]
        posted += len(here)
        shown.append(
            {
                "name": task.path.name,
                "id": task.id,
                "title": task.title,
                "limits": known.length,
                "needs": list(known.needs),
                "passes": _row(task, "Pass"),
                "credit": known.credit,
                "posted": f"Posted here: {len(here)}, {known.tried}" if here else "",
                "own": [_own(one) for one in step.own],
                "best": step.best.record.run_id if step.best else "",
                "command": _run(task),
            }
        )
    return {"steps": shown, "next": advice(steps), "begun": any(s.own for s in steps), "posted": posted}
