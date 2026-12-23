"""Find, filter and check the rollouts posted next to each task.

from core.rollouts import load_catalog

for rollout in load_catalog().select(capability="interactive_rule_discovery", model="opus").rollouts:
    print(rollout.record.run_id, rollout.record.verdict.passed, rollout.path)
"""

from __future__ import annotations

import argparse
import contextlib
import json
import re
import tomllib
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from tarfile import TarError
from typing import get_args

from core import seal, tasks
from core.errors import UsageError, suggest
from core.models import harness_label, is_isolated
from core.probes import UnavailableError, load_environment
from core.submissions import SUBMISSION, TOO_LARGE, contents, is_as_packed
from core.tasks import Task
from interfaces import (
    CLAUDE_HARNESS,
    AgentUsage,
    Check,
    GameEnvironment,
    PlayerModel,
    Replay,
    RolloutRecord,
    Status,
    Verdict,
)
from interfaces.rollout import ROLLOUT_SCHEMA, RunStatus
from interfaces.serialization import JsonObject

CATALOG_SCHEMA = "cge-catalog/1"
RESULTS = ("Wins", "Losses", "Draws", "Not finished")
ENVIRONMENT_ID = re.compile(r"[\w-]+/[\w-]+")
RUN_STATUSES: tuple[str, ...] = get_args(RunStatus.__value__)
# How the detail of a check starts when this machine cannot run the game. It says nothing about the rollout.
NOT_PLAYED = "NOT PLAYED BACK"
SKIPPED = "SKIPPED"
PLAYBACK = "replay plays back identically"
# These were posted before attempts kept what the agent handed in, so nobody can grade them again. Each
# has the hash of its folder instead, which must never change, and no attempt is ever added.
FIRST_ATTEMPTS = Path(__file__).with_name("first_attempts.txt")
# What reading a hand-edited or damaged JSON file can raise.
BAD_DATA = (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError)

PRIVATE = {
    "home path": re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\+Users\\+)[\w.-]+"),
    "email address": re.compile(
        # In JSON, a decorator at the start of a line reads "\n@pytest.mark", which is not an address.
        # git@github.com:a/b is how Git writes the place of a repository.
        r"(?<![\w.+-])(?!git@)(?!(?<=\\)[nrt]@)[\w.+-]+@(?!example\.(?:com|org|net)\b)(?:[\w-]+\.)+(?!(?:png|jpe?g|gif|svg|webp)\b)[A-Za-z]{2,}\b"
    ),
    "API key or token": re.compile(
        # Transcripts are JSON, so a key at the start of a line follows the two characters "\n".
        r"(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))"
        r"(?:sk-[\w-]{20,}|gh[opsur]_\w{20,}|github_pat_\w{20,}|(?:AKIA|ASIA)[A-Z0-9]{16}\b|AIza[\w-]{30,}"
        r"|xox[abeoprs]-[\w-]{10,}|hf_[A-Za-z0-9]{20,}|eyJ[\w-]{10,}\.eyJ[\w-]{10,})"
        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
        r"|(?i:bearer\s+[\w.~+/-]{20,})"
        r"|(?i:(?:api_?key|token|secret|password)[\\\"']*\s*[:=]\s*[\\\"']*[\w-]{20,})"
    ),
}
# In megabytes of compressed pictures, something like `a@b.cd` turns up by chance. This does not.
BINARY_ADDRESS = re.compile(
    r"(?<![\w.+-])(?!git@)[A-Za-z][\w.+-]{2,}@(?!example\.)(?:[A-Za-z0-9-]{2,}\.)+[a-z]{2,6}\b"
)


def parse_record(data: JsonObject) -> RolloutRecord:
    if data.get("schema") != ROLLOUT_SCHEMA:
        raise ValueError(f"expected schema {ROLLOUT_SCHEMA}, got {data.get('schema')!r}")
    if data["status"] not in RUN_STATUSES:
        raise ValueError(f"unknown status {data['status']!r}")
    if not isinstance(data["has_replay"], bool):
        raise TypeError("has_replay must be true or false")
    return RolloutRecord(
        run_id=str(data["run_id"]),
        task=str(data["task"]),
        task_version=str(data["task_version"]),
        task_hash=str(data["task_hash"]),
        environment_version=str(data["environment_version"]),
        model=str(data["model"]),
        effort=str(data["effort"]),
        started_at=str(data["started_at"]),
        duration_sec=float(data["duration_sec"]),
        status=data["status"],
        verdict=Verdict.from_json(data["verdict"]),
        agents=tuple(
            AgentUsage(int(a["turns"]), int(a["tool_calls"]), int(a["input_tokens"]), int(a["output_tokens"]))
            for a in data["agents"]
        ),
        final_messages=tuple(str(m) for m in data["final_messages"]),
        has_replay=data["has_replay"],
        regraded_from=None if data.get("regraded_from") is None else str(data["regraded_from"]),
        players=tuple(PlayerModel.from_json(p) for p in data.get("players", ())),
        harness=str(data.get("harness", CLAUDE_HARNESS)),
    )


def load_record(folder: Path) -> RolloutRecord:
    return parse_record(json.loads((folder / "rollout.json").read_text(encoding="utf-8")))


def load_replay(file: Path) -> Replay:
    return Replay.from_json(json.loads(file.read_text(encoding="utf-8")))


def environment_directory(environment_id: str) -> Path:
    if not ENVIRONMENT_ID.fullmatch(environment_id):
        raise ValueError(f"environment ids look like user/name, got {environment_id!r}")
    user, name = environment_id.split("/")
    return tasks.ENVIRONMENTS / tasks.shard(user) / user / name / "environment"


def rollout_folders(task_path: Path) -> list[Path]:
    return sorted(p for p in (task_path / "rollouts").glob("*/*") if p.is_dir())


# --- catalog ---


@dataclass(frozen=True, slots=True)
class EnvironmentEntry:
    id: str
    version: str
    title: str
    description: str
    path: Path

    def to_json(self) -> JsonObject:
        return {
            "id": self.id,
            "version": self.version,
            "title": self.title,
            "description": self.description,
            "path": _relative(self.path),
        }


@dataclass(frozen=True, slots=True)
class PostedRollout:
    """`current` is false when the task, or the version of its game, has changed since the attempt."""

    record: RolloutRecord
    path: Path
    current: bool

    def replay(self) -> Replay | None:
        return load_replay(self.path / "replay.json") if self.record.has_replay else None

    def transcripts(self) -> list[list[JsonObject]]:
        """One list of messages and tool calls per player."""
        files = sorted(self.path.glob("transcript*.jsonl"), key=lambda p: (len(p.name), p.name))
        return [
            [json.loads(line) for line in f.read_text(encoding="utf-8").split("\n") if line] for f in files
        ]

    def to_json(self) -> JsonObject:
        return {**self.record.to_json(), "path": _relative(self.path), "current": self.current}


@dataclass(frozen=True, slots=True)
class Catalog:
    environments: tuple[EnvironmentEntry, ...]
    tasks: tuple[Task, ...]
    rollouts: tuple[PostedRollout, ...]

    def select(
        self, *, capability: str | None = None, model: str | None = None, task: str | None = None
    ) -> Catalog:
        """`model` matches any part of the name. `task` is a full id or the end of one."""
        chosen = tuple(
            t
            for t in self.tasks
            if (capability is None or capability in t.capabilities)
            and (task is None or t.id == task or t.id.endswith("/" + task))
        )
        ids = {t.id for t in chosen}
        homes = {t.environment_dir for t in chosen}
        everything = capability is None and task is None
        return Catalog(
            tuple(e for e in self.environments if everything or e.path in homes),
            chosen,
            tuple(
                r
                for r in self.rollouts
                if r.record.task in ids and (model is None or model in r.record.model)
            ),
        )

    def to_json(self) -> JsonObject:
        return {
            "schema": CATALOG_SCHEMA,
            "environments": [e.to_json() for e in self.environments],
            "tasks": [_task_json(t) for t in self.tasks],
            "rollouts": [r.to_json() for r in self.rollouts],
        }

    def leaderboard(self) -> str:
        """A Markdown table of passes/attempts. Attempts at an older version of a task do not count.

        One model in two harnesses gets two rows, because the harness is part of what was measured.
        Competitive tasks have a winner instead of a pass, so they are only in `standings`.
        """
        return self._scores(isolated=True)

    def outside(self) -> str:
        """The same for agents that had tools of their own, or nothing if there are none."""
        records = [r for r in self.rollouts if r.current and not is_isolated(r.record.harness)]
        warning = "Outside agents. They had their own tools, so do not compare them with the results above."
        return f"{warning}\n\n{self._scores(isolated=False)}" if records else ""

    def _scores(self, *, isolated: bool) -> str:
        solo = [t for t in self.tasks if not t.competitive]
        ids = {t.id for t in solo}
        current = [
            r.record
            for r in self.rollouts
            if r.current and r.record.task in ids and is_isolated(r.record.harness) is isolated
        ]
        names = [t.path.name for t in solo]
        lines = [
            "| Model | Harness | " + " | ".join([*names, "Total"]) + " |",
            "|---" * (len(names) + 3) + "|",
        ]
        for model, harness in sorted({(r.model, r.harness) for r in current}):
            mine = [r for r in current if (r.model, r.harness) == (model, harness)]
            cells = [_score([r for r in mine if r.task == t.id]) for t in solo]
            lines.append("| " + " | ".join([model, harness, *cells, _score(mine)]) + " |")
        return "\n".join(lines)

    def standings(self) -> str:
        """A Markdown table of wins, losses and draws per model and seat, or nothing without such tasks."""
        contests = {t.id: t.path.name for t in self.tasks if t.competitive}
        if not contests:
            return ""
        tally: dict[tuple[str, str, str, int], Counter[str]] = {}
        for record in (r.record for r in self.rollouts if r.current and r.record.task in contests):
            for seat, player in enumerate(record.players):
                row = tally.setdefault(
                    (contests[record.task], player.model, player.harness, seat + 1), Counter()
                )
                row[_result(record.verdict, seat)] += 1
        lines = [
            "| Match | Model | Harness | Seat | " + " | ".join(RESULTS) + " |",
            "|---" * (4 + len(RESULTS)) + "|",
        ]
        lines += [
            f"| {name} | {model} | {harness} | player {seat} | "
            + " | ".join(str(row[r]) for r in RESULTS)
            + " |"
            for (name, model, harness, seat), row in sorted(tally.items())
        ]
        return "\n".join(lines)


def _score(records: list[RolloutRecord]) -> str:
    return f"{sum(r.verdict.passed for r in records)}/{len(records)}" if records else "-"


def _result(verdict: Verdict, seat: int) -> str:
    if not verdict.passed:
        return "Not finished"
    if verdict.winner is None:
        return "Draws"
    return "Wins" if verdict.winner == seat else "Losses"


def _relative(path: Path) -> str:
    return path.relative_to(tasks.ENVIRONMENTS.parent).as_posix()


def _task_json(task: Task) -> JsonObject:
    return {
        "id": task.id,
        "version": task.version,
        "hash": task.hash(),
        "title": task.title,
        "kind": task.kind,
        "capabilities": list(task.capabilities),
        "players": task.players,
        "competitive": task.competitive,
        "environment": task.id.rpartition("/")[0],
        "path": _relative(task.path),
    }


def _load_environment_entry(file: Path) -> EnvironmentEntry:
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    return EnvironmentEntry(
        str(data["id"]), str(data["version"]), str(data["title"]), str(data["description"]), file.parent
    )


def load_catalog() -> Catalog:
    found = tuple(tasks.all_tasks())
    rollouts: list[PostedRollout] = []
    for task in found:
        task_hash = task.hash()
        for folder in rollout_folders(task.path):
            try:
                record = load_record(folder)
            except BAD_DATA as error:
                raise ValueError(f"{_relative(folder)}: {error!r}; run `validate`") from error
            current = record.task_hash == task_hash and seal.is_current(task, record.environment_version)
            rollouts.append(PostedRollout(record, folder, current))
    files = sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml"))
    return Catalog(tuple(_load_environment_entry(f) for f in files), found, tuple(rollouts))


# --- validate ---


def _posted_files(root: Path) -> Iterator[tuple[str, bytes]]:
    for file in sorted(p for p in root.rglob("*") if p.is_file()):
        name = file.relative_to(root).as_posix()
        if file.name == SUBMISSION:
            for inside, data in contents(file):
                yield f"{name}/{inside}", data
        else:
            yield name, file.read_bytes()


def _private_kinds(text: str, *, binary: bool = False) -> list[str]:
    patterns = {**PRIVATE, "email address": BINARY_ADDRESS} if binary else PRIVATE
    return [kind for kind, pattern in patterns.items() if pattern.search(text)]


def scan_private(root: Path) -> list[str]:
    """Where private data seems to be. Leaves out the match itself: logs may be public."""
    found: list[str] = []
    for name, data in _posted_files(root):
        if kinds := _private_kinds(name):
            # The name is the leak, so it is not repeated either.
            found += [f"the name of a file: {kind}" for kind in kinds]
            name = "that file"
        if b"\0" in data:
            # Programs hold paths between zero bytes, and UTF-16 has one in every letter.
            texts = (data.replace(b"\0", b"\n"), data.replace(b"\0", b""))
            kinds = [
                k for text in texts for k in _private_kinds(text.decode("ascii", "replace"), binary=True)
            ]
            found += [f"{name} {kind}" for kind in dict.fromkeys(kinds)]
            continue
        for number, line in enumerate(data.decode(errors="replace").split("\n"), 1):
            found += [f"{name}:{number} {kind}" for kind in _private_kinds(line)]
    return found


def _difference(actual: JsonObject, recorded: JsonObject, fields: Iterable[str]) -> str | None:
    wrong = recorded.keys() ^ set(fields) | {f for f in recorded if recorded[f] != actual.get(f)}
    return f"differs in {', '.join(sorted(wrong))}" if wrong else None


def resimulate(environment: GameEnvironment, replay: Replay) -> str | None:
    """Play the recorded actions again. Returns the first difference, or None if every state matches.

    Replays may leave fields such as undo history out of their states, but always the same ones.
    Steps the environment has no action for, such as a passed turn, must leave the state alone.
    """
    environment.load_state(replay.initial_state)
    fields = replay.initial_state.keys()
    known = environment.action_names()
    if problem := _difference(environment.state(), replay.initial_state, fields):
        return f"the initial state {problem}"
    for number, step in enumerate(replay.steps, 1):
        if step.action.name in known:
            environment.step(step.action)
        if problem := _difference(environment.state(), step.state, fields):
            return f"step {number} ({step.action.name}) {problem}"
    status = environment.status()
    # A task may call an unfinished game lost, for example when its move budget runs out.
    if replay.outcome != status and (status, replay.outcome) != (Status.PLAYING, Status.LOST):
        return f"the outcome is {status.value}, but the replay says {replay.outcome.value}"
    return None


def check_replay(file: Path, environment_id: str) -> list[Check]:
    try:
        replay = load_replay(file)
    except BAD_DATA as error:
        return [Check("replay is readable", passed=False, detail=repr(error))]
    checks = [
        Check("replay environment matches", replay.environment == environment_id, replay.environment),
    ]
    directory = environment_directory(environment_id)
    if replay.meta.get("resimulate") is False:
        return [
            *checks,
            Check(PLAYBACK, passed=True, detail=f"{SKIPPED}: the replay sets meta.resimulate = false"),
        ]
    if not (directory / "environment.toml").is_file():
        return [
            *checks,
            Check(PLAYBACK, passed=True, detail=f"{SKIPPED}: this environment cannot be loaded here"),
        ]
    try:
        problem = resimulate(load_environment(directory), replay)
    except UnavailableError as error:
        return [*checks, Check(PLAYBACK, passed=False, detail=f"{NOT_PLAYED}: {error}")]
    except BAD_DATA as error:
        problem = f"playback stopped with {error!r}"
    return [*checks, Check(PLAYBACK, problem is None, problem or f"{len(replay.steps)} steps")]


def check_outcome(replay: Replay, verdict: Verdict, *, competitive: bool) -> Check:
    """A verdict may not claim more than the game it comes with. A match is told from player 1's side."""
    won = replay.outcome is Status.WON
    if not verdict.passed:
        fits, claim = True, "failed"  # A game can be won and still break another rule of the task.
    elif competitive:
        # A match that ends because a player stopped has a winner, but its game is still being played.
        fits = verdict.winner == 0 if won else replay.outcome is Status.PLAYING or verdict.winner != 0
        claim = "a draw" if verdict.winner is None else f"player {verdict.winner + 1} won"
    else:
        fits, claim = won, "passed"
    detail = "" if fits else f"the verdict says {claim}, but the replay ends as {replay.outcome.value}"
    return Check("verdict agrees with the replay", fits, detail)


def check_submission(folder: Path, task: Task) -> Check:
    """Whether what the agent handed in is here, or a good reason why not."""
    lines = (line.split() for line in FIRST_ATTEMPTS.read_text(encoding="utf-8").splitlines())
    first = {path: digest for digest, path in lines}
    if known := first.get(_relative(folder)):
        same = tasks.folder_hash(folder) == known
        detail = (
            "" if same else f"it is one of the first attempts, in core/{FIRST_ATTEMPTS.name}. Undo the change"
        )
        return Check("the attempt is as it was posted", same, detail)
    name = "what the agent handed in is here"
    if (folder / SUBMISSION).is_file():
        return Check(name, passed=True)
    if not (folder / TOO_LARGE).is_file():
        return Check(name, passed=False, detail=f"{SUBMISSION} is missing. `run` made it: post that too")
    if task.kind == "session":
        # That is a log of moves, and no agent can say so much.
        return Check(name, passed=False, detail=f"{TOO_LARGE} is only for tasks where agents make files")
    return Check(name, passed=True, detail=f"{TOO_LARGE} stands in for it")


def check_rollout(folder: Path, task: Task) -> list[Check]:
    try:
        leaks = scan_private(folder)
        if (folder / SUBMISSION).is_file() and not is_as_packed(folder / SUBMISSION):
            leaks.append(f"{SUBMISSION} is not as `run` made it, so it may hold more than its files")
    except (UsageError, TarError, OSError, ValueError) as error:
        leaks = [f"{SUBMISSION} cannot be searched: {error}"]
    # Names of files can hold letters that no terminal prints.
    found = "; ".join(leaks).encode("utf-8", "backslashreplace").decode()
    checks = [Check("no private data", not leaks, found)]
    try:
        record = load_record(folder)
    except BAD_DATA as error:
        return [*checks, Check("rollout.json is readable", passed=False, detail=repr(error))]
    names = (folder.parent.name, folder.name) == (record.model, record.run_id)
    checks += [
        Check("folders match", names, f"{record.model}/{record.run_id}"),
        Check("task matches", record.task == task.id, record.task),
        Check(
            "task is current",
            record.task_hash == task.hash(),
            f"ran against v{record.task_version}, now v{task.version}",
        ),
    ]
    checks.append(check_submission(folder, task))
    now = task.environment_version()
    checks.append(
        Check(
            "environment is current",
            seal.is_current(task, record.environment_version),
            f"played in v{record.environment_version}, now v{now}",
        )
    )
    # Records from before seats could differ have no lineup.
    if record.players or task.competitive:
        named = len(record.players) == task.players and record.model == task.matchup(
            p.model for p in record.players
        )
        checks.append(Check("players match the folder", named))
    if record.players:
        checks.append(
            Check("harness is named", record.harness == harness_label(record.players), record.harness)
        )
    winner = record.verdict.winner
    if winner is not None:
        checks.append(Check("winner is a player", task.competitive and winner < task.players))
    replay = folder / "replay.json"
    checks.append(Check("has_replay is accurate", record.has_replay == replay.is_file()))
    if record.has_replay and replay.is_file():
        checks += check_replay(replay, task.id.rpartition("/")[0])
        with contextlib.suppress(*BAD_DATA):  # An unreadable replay is reported above.
            checks.append(check_outcome(load_replay(replay), record.verdict, competitive=task.competitive))
    return checks


def validate() -> Iterator[tuple[str, list[Check]]]:
    """Checks for every posted rollout, one folder at a time."""
    for file in sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        if problem := seal.problem(file.parent):
            yield _relative(file.parent), [Check("the game is as sealed", passed=False, detail=problem)]
    for root in sorted(tasks.ENVIRONMENTS.glob("*/*/*/derived_tasks/*/rollouts")):
        folders = rollout_folders(root.parent)
        strays = [
            p.relative_to(root).as_posix()
            for p in sorted(root.glob("*")) + sorted(root.glob("*/*"))
            if p.is_file() and p.name not in ("README.md", ".gitkeep", ".DS_Store")
        ]
        if strays:
            yield (
                _relative(root),
                [Check("files are in <model>/<run_id>/", passed=False, detail=", ".join(strays))],
            )
        above = [p for p in root.parents if tasks.ENVIRONMENTS in p.parents]
        if links := [_relative(p) for p in (*above, root, *sorted(root.rglob("*"))) if p.is_symlink()]:
            # Git names a link and not what is behind it, so a pull request could post an attempt unseen.
            yield _relative(root), [Check("there are no links", passed=False, detail=", ".join(links))]
        try:
            task = tasks.load_task(root.parent)
        except BAD_DATA as error:
            if folders:
                yield _relative(root), [Check("task loads", passed=False, detail=repr(error))]
            continue
        for folder in folders:
            yield _relative(folder), check_rollout(folder, task)


# --- commands ---


def cmd_validate(args: argparse.Namespace) -> bool:
    """Fails also when a game could not run, because a check that did not happen must not look like one."""
    total = failed = played = skipped = 0
    not_played: Counter[str] = Counter()
    for name, checks in validate():
        total += 1
        for check in checks:
            if check.name == PLAYBACK and not check.detail.startswith(NOT_PLAYED):
                skipped += check.detail.startswith(SKIPPED)
                played += not check.detail.startswith(SKIPPED)
        waiting = [c for c in checks if c.detail.startswith(NOT_PLAYED)]
        if waiting and not args.all:
            not_played[Path(name).parts[3]] += 1
            checks = [c for c in checks if c not in waiting]
        failed += not all(c.passed for c in checks)
        shown = checks if args.all else [c for c in checks if not c.passed]
        if shown:
            print(name)
        for item in shown:
            print(f"  {'ok  ' if item.passed else 'FAIL'} {item.name} {item.detail}".rstrip())
    print(f"{total} checked, {failed} failed. {played} replays were played again, move by move")
    if skipped:
        print(f"{skipped} replays cannot be played again, so their moves were not compared")
    for game, count in not_played.items():
        print(f"{count} replays of {game} were not played back: this machine cannot run that game yet.")
    if not_played:
        print("`uv run python -m core.cli doctor` says what to set up. Every other check was made.")
    return failed == 0 and not not_played


def cmd_catalog(args: argparse.Namespace) -> bool:
    everything = load_catalog()
    if args.capability and args.capability not in tasks.capabilities():
        known = suggest(args.capability, list(tasks.capabilities()))
        raise UsageError(f"there is no capability called {args.capability!r}. {known}")
    catalog = everything.select(capability=args.capability, model=args.model, task=args.task)
    if args.task and not everything.select(task=args.task).tasks:
        known = suggest(args.task, [t.path.name for t in everything.tasks])
        raise UsageError(f"there is no task called {args.task!r}. {known}")
    if args.json:
        print(json.dumps(catalog.to_json(), indent=2, ensure_ascii=False))
    else:
        tables = (catalog.leaderboard(), catalog.standings(), catalog.outside())
        print("\n\n".join(table for table in tables if table))
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    checking = commands.add_parser("validate", help="check every posted rollout")
    checking.add_argument("--all", action="store_true", help="show the checks that passed too")
    checking.set_defaults(run=cmd_validate)

    catalog = commands.add_parser("catalog", help="a leaderboard, or an index of everything with --json")
    catalog.add_argument("--json", action="store_true")
    catalog.add_argument("--capability", help="a name from taxonomy/taxonomy.toml")
    catalog.add_argument("--model", help="any part of a model name")
    catalog.add_argument("--task", help="a task id, or the end of one")
    catalog.set_defaults(run=cmd_catalog)
