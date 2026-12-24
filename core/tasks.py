"""Find and load environments, tasks and benchmarks from the repository tree."""

from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from core.errors import UsageError, suggest
from core.models import TOGETHER, VERSUS, seat
from interfaces import PlayerModel
from interfaces.serialization import JsonObject

REPO = Path(__file__).resolve().parent.parent
ENVIRONMENTS = REPO / "playtest_environments"
TASK_SCHEMA = "cge-task/1"


type TaskKind = Literal["session", "workspace"]


@dataclass(frozen=True, slots=True)
class Task:
    """`session` tasks give agents tools backed by a live game container.

    `workspace` tasks give the agent a shell in a container and collect files afterwards.
    """

    id: str
    version: str
    title: str
    kind: TaskKind
    capabilities: tuple[str, ...]
    path: Path
    players: int
    competitive: bool
    max_turns: int
    agent_timeout_sec: float
    verifier_timeout_sec: float
    workdir: str
    artifacts: tuple[str, ...]
    image_tool: bool

    @property
    def directory(self) -> Path:
        return self.path / "task"

    @property
    def rollouts(self) -> Path:
        return self.path / "rollouts"

    @property
    def environment_dir(self) -> Path:
        return self.path.parent.parent / "environment"

    def instruction(self, player: int) -> str:
        text = (self.directory / "instruction.md").read_text(encoding="utf-8")
        return text.replace("{{player}}", str(player + 1))

    def lineup(self, models: Sequence[str], efforts: Sequence[str] = ()) -> tuple[PlayerModel, ...]:
        """Who plays each seat, player 1 first. One value means everyone."""
        for what, values in (("model", models), ("effort", efforts or ["default"])):
            if len(values) not in (1, self.players):
                raise UsageError(
                    f"{self.id} is for one player, so give one {what}, not {len(values)}"
                    if self.players == 1
                    else f"{self.id} has {self.players} players, so give 1 or {self.players} {what}s, "
                    f"not {len(values)}"
                )
        seats = range(self.players)
        everyone = [models[i % len(models)] for i in seats]
        levels = [efforts[i % len(efforts)] if efforts else "default" for i in seats]
        return tuple(seat(m, e) for m, e in zip(everyone, levels, strict=True))

    def matchup(self, names: Iterable[str]) -> str:
        """One name for the whole lineup. A match always names both sides, even when they are the same."""
        listed = list(names)
        if self.competitive:
            return VERSUS.join(listed)
        return listed[0] if len(set(listed)) == 1 else TOGETHER.join(listed)

    def environment_version(self) -> str:
        return str(_read_toml(self.environment_dir / "environment.toml")["version"])

    def hash(self) -> str:
        """Covers every file in `task/`, so a rollout is tied to the exact task it attempted."""
        return folder_hash(self.directory)


def folder_hash(folder: Path) -> str:
    """Covers the name and content of every file in it."""
    digest = hashlib.sha256()
    files = (p for p in folder.rglob("*") if p.is_file())
    # By parts. Windows sorts whole paths without regard to capitals, which would change the hash there.
    for file in sorted(files, key=lambda p: p.relative_to(folder).parts):
        if "__pycache__" in file.parts or file.name == ".DS_Store":
            continue
        digest.update(file.relative_to(folder).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(file.read_bytes()).digest())
    return "sha256:" + digest.hexdigest()


def _read_toml(path: Path) -> JsonObject:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def capabilities() -> JsonObject:
    return dict(_read_toml(REPO / "taxonomy" / "taxonomy.toml")["capabilities"])


def shard(username: str) -> str:
    """The folder that holds a contributor's work: the first two letters of their GitHub name."""
    return username.lower()[:2]


def load_task(path: Path) -> Task:
    data = _read_toml(path / "task" / "task.toml")
    if data.get("schema") != TASK_SCHEMA:
        raise ValueError(f"{path}: expected schema {TASK_SCHEMA}")
    _, user, environment, _, name = path.relative_to(ENVIRONMENTS).parts
    expected = f"{user}/{environment}/{name}"
    if data["id"] != expected:
        raise ValueError(f"{path}: id is {data['id']!r}, but the folder says {expected!r}")
    if data["kind"] not in ("session", "workspace"):
        raise ValueError(f"{path}: unknown kind {data['kind']!r}")
    unknown = set(data["capabilities"]) - set(capabilities())
    if unknown:
        raise ValueError(f"{path}: not in the taxonomy: {sorted(unknown)}")
    workspace: JsonObject = data.get("workspace", {})
    players = int(data["agent"].get("players", 1))
    competitive = data["agent"].get("competitive", False)
    if not isinstance(competitive, bool) or (competitive and players < 2):
        raise ValueError(f"{path}: competitive must be true or false, and needs at least two players")
    return Task(
        id=data["id"],
        version=data["version"],
        title=data["title"],
        kind=data["kind"],
        capabilities=tuple(data["capabilities"]),
        path=path,
        players=players,
        competitive=competitive,
        max_turns=int(data["agent"]["max_turns"]),
        agent_timeout_sec=float(data["agent"]["timeout_sec"]),
        verifier_timeout_sec=float(data["verifier"]["timeout_sec"]),
        workdir=str(workspace.get("workdir", "/workspace")),
        artifacts=tuple(workspace.get("artifacts", ())),
        image_tool=bool(workspace.get("image_tool", False)),
    )


def all_tasks() -> list[Task]:
    return [
        load_task(p.parent.parent) for p in sorted(ENVIRONMENTS.glob("*/*/*/derived_tasks/*/task/task.toml"))
    ]


def find_task(name: str, among: Sequence[Task] | None = None) -> Task:
    """Accepts a full id, any unique ending of one such as `basic_play_test`, or a game with only one task.

    `among` saves reading all tasks again, for whoever looks for several.
    """
    found = all_tasks() if among is None else among
    matches = [t for t in found if t.id == name or t.id.endswith("/" + name)]
    if not matches and any(p.parent.name == name for p in ENVIRONMENTS.glob("*/*/*/environment")):
        matches = [t for t in found if t.environment_dir.parent.name == name]
        if len(matches) != 1:
            names = ", ".join(t.path.name for t in matches)
            raise UsageError(
                f"{name} is a game. " + (f"Its tasks are: {names}" if names else "It has no tasks yet")
            )
    if not matches:
        raise UsageError(f"there is no task called {name!r}. {suggest(name, [t.path.name for t in found])}")
    if len(matches) > 1:
        raise UsageError(f"{name!r} matches {len(matches)} tasks. Use a full id: {[t.id for t in matches]}")
    return matches[0]


def benchmark_tasks(name: str) -> list[Task]:
    data = _read_toml(REPO / "benchmarks" / f"{name}.toml")
    found = all_tasks()
    return [find_task(entry, found) for entry in data["tasks"]]


def ladder_step(task: Task, by: int) -> Task | None:
    """The task so many steps above this one in `benchmarks/ladder.toml`, or below it. None at both ends."""
    if not (REPO / "benchmarks" / "ladder.toml").is_file():  # someone's own copy may have no ladder
        return None
    steps = benchmark_tasks("ladder")
    at = next((n for n, step in enumerate(steps) if step.id == task.id), None)
    return steps[at + by] if at is not None and 0 <= at + by < len(steps) else None


def benchmark_words(name: str) -> tuple[str, str]:
    """The title and the description."""
    data = _read_toml(REPO / "benchmarks" / f"{name}.toml")
    return str(data["title"]), str(data["description"])
