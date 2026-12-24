"""The ladder as a page: eight steps from one small repair to a bot that wins a whole game.

It shows what each step asks, what the reader's own attempts in `runs/` achieved there, and what to do next.
Attempts that are posted in the repository are counted apart. Nothing is shown that is not in a record.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from core import films, replay, seal
from core.doctor import CLI
from core.listing import facts
from core.models import OPENAI_HARNESS, OUTSIDE
from core.rollouts import BAD_DATA, Catalog, load_record
from core.tasks import Task, benchmark_tasks
from interfaces import CLAUDE_HARNESS, RolloutRecord
from interfaces.serialization import JsonObject

LADDER = "ladder"
HERE = Path(__file__).resolve().parent / "ladder_page"
POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:\">"
)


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


# How to give a task to a model. The commands are those of docs/models.md and docs/your-agent.md, and a test
# keeps them alike. `{task}` is filled in on the page.
WAYS: tuple[JsonObject, ...] = (
    {
        "id": "claude",
        "label": "Claude",
        "setup": "uv sync --all-extras",
        "words": "It uses your own Claude login.",
        "command": f"{CLI} run {{task}} --model claude-haiku-5-5",
    },
    {
        "id": "openai",
        "label": "OpenAI or similar",
        "setup": "uv sync",
        "words": "First set OPENAI_API_KEY, OPENAI_BASE_URL or both in the terminal: see docs/models.md.",
        "command": f"{CLI} run {{task}} --model openai:<name>",
    },
    {
        "id": "agent",
        "label": "Codex, Gemini CLI, \u2026",
        "setup": "uv sync --all-extras",
        "words": "It prints what your agent needs. docs/your-agent.md has a recipe for each agent.",
        "command": f"{CLI} join {{task}} --agent codex --model <the model it uses>",
    },
)
# What may stand in a command that somebody copies. A record can hold any text.
PLAIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/\[\]-]*")


def ways(last: RolloutRecord | None) -> tuple[list[JsonObject], str]:
    """The ways to run a model, and which one to begin with: that of the reader's last attempt, filled in."""
    found = [dict(way) for way in WAYS]
    if last is None or len(last.players) != 1:
        return found, "claude"
    [player] = last.players
    name = player.requested or player.model
    way, words = {
        CLAUDE_HARNESS: ("claude", ("claude-haiku-5-5", name)),
        OPENAI_HARNESS: ("openai", ("openai:<name>", f"openai:{name}")),
    }.get(player.harness, ("agent", ("<the model it uses>", name)))
    agent = player.harness.removeprefix(OUTSIDE)
    for one in found:
        if one["id"] == way and PLAIN_NAME.fullmatch(name) and PLAIN_NAME.fullmatch(agent):
            one["command"] = str(one["command"]).replace(*words)
            if way == "agent":
                one["command"] = str(one["command"]).replace("--agent codex", f"--agent {agent}")
    return found, way


def newest(steps: Sequence[Step]) -> tuple[Own, int] | None:
    """The last attempt that counts, and its step."""
    tried = [(one, number) for number, step in enumerate(steps) for one in step.counted]
    return max(tried, key=lambda pair: pair[0].record.started_at, default=None)


def advice(steps: Sequence[Step]) -> tuple[int, str]:
    """The step to take next, by the rule in docs/models.md: up after a pass, down when it gets nowhere."""
    if not (found := newest(steps)):
        return 0, "Begin with step 1."
    last, at = found
    name = last.record.model

    def passed(number: int) -> bool:
        return any(
            one.record.verdict.passed
            and (one.record.model, one.record.harness) == (name, last.record.harness)
            for one in steps[number].counted
        )

    if last.record.verdict.passed:
        left = [n for n in range(at + 1, len(steps)) if not passed(n)]
        if not left:
            return at, f"{name} passed step {at + 1}, and no higher step is left."
        return left[0], f"{name} passed step {at + 1}. Next: step {left[0] + 1}."
    if last.record.verdict.reward == 0 and at and not passed(at - 1):
        return at - 1, f"{name} got nowhere on step {at + 1}. Go one down, to step {at}."
    return at, f"{name} did not pass step {at + 1} yet. Try it again."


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
    """Everything that the page says, as values. Whoever serves it adds the pictures and the links."""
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
                "minutes": known.limit_minutes,
                "limits": known.length,
                "needs": list(known.needs),
                "passes": _row(task, "Pass"),
                "posted": len(here),
                "tried": known.tried,
                "own": [_own(one) for one in step.own],
                "best": step.best.record.run_id if step.best else "",
            }
        )
    last = newest(steps)
    found, way = ways(last[0].record if last else None)
    at, words = advice(steps)
    return {
        "steps": shown,
        "next": {"step": at, "words": words},
        "begun": any(step.own for step in steps),
        "posted": posted,
        "ways": found,
        "way": way,
        "look": f"{CLI} replay deeproot",
        "again": "",
    }


def page(facts: JsonObject, *, whole: bool = False) -> str:
    """The page with these facts. `whole` puts its style and its script inside, for one file."""
    # Without "<", nothing in a record can close the script tag that it sits in.
    text = json.dumps(facts).replace("<", "\\u003c")
    html = (HERE / "ladder.html").read_text(encoding="utf-8").replace('id="told">', f'id="told">{text}', 1)
    if not whole:
        return html
    style, script = ((HERE / name).read_text(encoding="utf-8") for name in ("ladder.css", "ladder.js"))
    html = html.replace("<head>", f"<head>\n{POLICY}", 1)
    html = html.replace('<link rel="stylesheet" href="/ladder.css">', f"<style>\n{style}</style>", 1)
    html = html.replace('<script src="/ladder.js" defer></script>', "", 1)
    return html.replace("</body>", f"<script>\n{script}</script>\n</body>", 1)
