"""Run an attempt at a task, grade it in a separate container and record the rollout."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import itertools
import json
import shutil
import tempfile
import time
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core import seal, story
from core.containers import Session, Workspace, build, end_gradings, verify
from core.errors import InfraError, UsageError
from core.harness import AgentRun, load, plain
from core.models import harness_label
from core.submissions import MAX_BYTES, SUBMISSION, pack, unpack
from core.tasks import REPO, Task, find_task, ladder_step
from interfaces import (
    AgentUsage,
    ImageContent,
    PlayerModel,
    RolloutRecord,
    TextContent,
    ToolCall,
    ToolResult,
    ToolSpec,
    Verdict,
)
from interfaces.rollout import RunStatus
from interfaces.serialization import JsonObject, canonical_json

BASH = ToolSpec(
    "bash",
    "Run a bash command in your container and return its output and exit code. Not interactive. No network.",
    {
        "type": "object",
        "properties": {
            "command": {"type": "string"},
            "timeout_sec": {"type": "integer", "minimum": 1, "maximum": 600, "default": 120},
        },
        "required": ["command"],
    },
)
VIEW_IMAGE = ToolSpec(
    "view_image",
    "Look at a PNG file in your container.",
    {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]},
)
MAX_COMMAND_BYTES = 120_000
MAX_IMAGE_BYTES = 3 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def text_result(text: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(text),), is_error=is_error)


class TurnTaker:
    """Lets isolated agents share a session: a call that must wait is retried after someone else acts."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._changed = asyncio.Condition()

    async def call(self, player: int, tool: str, arguments: JsonObject) -> ToolResult:
        result = await self._until_ready(ToolCall(tool, arguments, player))
        if result.follow_up is None:
            return result
        after = await self._until_ready(ToolCall(result.follow_up, {}, player))
        return ToolResult(result.content + after.content, is_error=result.is_error or after.is_error)

    async def leave(self, player: int) -> None:
        async with self._changed:
            await self._session.leave(player)
            self._changed.notify_all()

    async def _until_ready(self, call: ToolCall) -> ToolResult:
        async with self._changed:
            while (result := await self._session.call(call)).wait:
                await self._changed.wait()
            self._changed.notify_all()
            return result


def workspace_tool(workspace: Workspace, tool: str, arguments: JsonObject) -> ToolResult:
    if tool == "bash":
        limit = max(1, min(int(arguments.get("timeout_sec") or 120), 600))
        command = str(arguments["command"])
        # The system takes neither as one argument, and says so with an exception.
        if "\0" in command or len(command.encode()) > MAX_COMMAND_BYTES:
            return text_result(
                f"Nothing was done: a command has at most {MAX_COMMAND_BYTES // 1000} kB and no zero bytes. "
                "Write long files in several parts.",
                is_error=True,
            )
        code, output = workspace.bash(command, limit)
        return text_result(f"{output}\n[exit code {code}]".strip())
    try:
        data = workspace.read(str(arguments["path"]).replace("\0", ""), MAX_IMAGE_BYTES + 1)
    except FileNotFoundError:
        return text_result("No such file.", is_error=True)
    if not data.startswith(PNG_MAGIC):
        return text_result("That file is not a PNG.", is_error=True)
    if len(data) > MAX_IMAGE_BYTES:
        return text_result(
            f"That image is over {MAX_IMAGE_BYTES // 1024**2} MB. Make it smaller.", is_error=True
        )
    return ToolResult((ImageContent(base64.b64encode(data).decode()),))


@dataclass(frozen=True, slots=True)
class Attempt:
    status: RunStatus
    transcripts: tuple[list[JsonObject], ...]
    final_messages: tuple[str, ...]
    usage: tuple[AgentUsage, ...]
    # Set when the clock did not start with the containers, because somebody had to connect first.
    seconds: float | None = None


type PlayerHandler = Callable[[int, str, JsonObject], Awaitable[ToolResult]]
type Leave = Callable[[int], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class Arena:
    """What a contestant can touch while attempting a task."""

    tools: list[ToolSpec]
    handler: PlayerHandler
    leave: Leave
    workspace: Workspace | None


type Contestant = Callable[[Task, Arena], Awaitable[Attempt]]

NO_ATTEMPT = Attempt("completed", (), (), ())


def _news() -> Iterator[int]:
    """Seconds after which a waiting person hears how far it is: soon at first, then every ten minutes."""
    yield from (30, 60, 120, 300)
    yield from itertools.count(600, 600)


def model_contestant(lineup: Sequence[PlayerModel], say: Callable[[str], None] | None = None) -> Contestant:
    async def play(task: Task, arena: Arena) -> Attempt:
        runs = [AgentRun() for _ in range(task.players)]
        broken: asyncio.Future[None] = asyncio.get_running_loop().create_future()

        async def one(player: int, seat: PlayerModel) -> None:
            async def handle(tool: str, arguments: JsonObject) -> ToolResult:
                try:
                    return await arena.handler(player, tool, arguments)
                except InfraError as error:
                    # The SDK would show this to the model as a failed tool call and play on.
                    if not broken.done():
                        broken.set_exception(error)
                    raise

            await load(seat.harness)(
                runs[player], model=seat.requested or seat.model,
                effort=None if seat.effort == "default" else seat.effort, prompt=task.instruction(player),
                tools=arena.tools, handler=handle, max_turns=task.max_turns,
            )  # fmt: skip
            await arena.leave(player)

        async def stop_when_broken() -> None:
            await broken

        async def tell_how_far(say: Callable[[str], None]) -> None:
            began = time.monotonic()
            for moment in _news():
                await asyncio.sleep(max(0.0, began + moment - time.monotonic()))
                turns, calls = max(r.turns for r in runs), sum(r.tool_calls for r in runs)
                after = f"{moment // 60} min" if moment >= 60 else f"{moment} seconds"
                far = f"turn {turns} of {task.max_turns}, {calls} tool calls" if turns else "no answer yet"
                say(f"{task.path.name}, {after}: {far}")

        status: RunStatus = "completed"
        try:
            async with asyncio.timeout(task.agent_timeout_sec), asyncio.TaskGroup() as group:
                watcher = group.create_task(stop_when_broken())
                teller = group.create_task(tell_how_far(say)) if say else None
                await asyncio.wait([group.create_task(one(i, seat)) for i, seat in enumerate(lineup)])
                if teller:
                    teller.cancel()
                if not broken.done():
                    watcher.cancel()
        except TimeoutError:
            status = "timeout"
        except ExceptionGroup as group_error:
            reasons = dict.fromkeys(str(e) for e in group_error.exceptions)
            raise InfraError("; ".join(reasons)) from group_error
        return Attempt(
            status,
            tuple(r.transcript for r in runs),
            tuple(r.final_message for r in runs),
            tuple(r.usage() for r in runs),
        )

    return play


async def oracle(task: Task, arena: Arena) -> Attempt:
    """Apply the task's own reference solution. It must always pass."""
    workspace = arena.workspace
    if workspace is not None:
        with tempfile.TemporaryDirectory(prefix="cge-solution-") as name:
            # Running the tests leaves caches there, which are not a part of the task.
            clean = Path(name).resolve() / "solution"
            shutil.copytree(task.directory / "solution", clean, ignore=shutil.ignore_patterns("__pycache__"))
            workspace.copy_in(clean, "/solution")
        code, output = workspace.bash("bash /solution/solve.sh", 600)
        if code != 0:
            raise InfraError(f"reference solution failed: {output}")
        return NO_ATTEMPT
    for entry in json.loads((task.directory / "solution" / "actions.json").read_text(encoding="utf-8")):
        call = ToolCall.from_json(entry)
        result = await arena.handler(call.player, call.tool, call.arguments)
        if result.is_error:
            raise InfraError(f"reference solution was refused: {result.to_json()}")
    return NO_ATTEMPT


async def nothing(task: Task, arena: Arena) -> Attempt:
    """Do nothing at all. It must never pass."""
    return NO_ATTEMPT


@dataclass(frozen=True, slots=True)
class Result:
    attempt: Attempt
    verdict: Verdict


async def attempt(task: Task, contestant: Contestant, output: Path) -> Result:
    """Leaves `submission/`, `verdict/` and transcripts in `output`."""
    verifier_image = await asyncio.to_thread(build, task, "verifier")
    submission, verdict_dir = output / "submission", output / "verdict"
    submission.mkdir(parents=True)
    verdict_dir.mkdir()
    image = await asyncio.to_thread(build, task, task.kind)
    if task.kind == "session":
        async with Session(image) as session:
            turns = TurnTaker(session)
            # The oracle plays every seat from one script, so it must not wait for its own next turn.
            direct = contestant is oracle

            async def in_session(player: int, tool: str, arguments: JsonObject) -> ToolResult:
                if direct:
                    return await session.call(ToolCall(tool, arguments, player))
                return await turns.call(player, tool, arguments)

            played = await contestant(task, Arena(await session.tools(), in_session, turns.leave, None))
            exported = canonical_json(await session.export())
        (submission / "session.json").write_text(exported, encoding="utf-8")
    else:
        with Workspace(image, task.workdir) as workspace:

            async def in_workspace(player: int, tool: str, arguments: JsonObject) -> ToolResult:
                return await asyncio.to_thread(workspace_tool, workspace, tool, arguments)

            async def stay(player: int) -> None:
                """Workspaces have nobody else to wait for."""

            tools = [BASH, VIEW_IMAGE] if task.image_tool else [BASH]
            played = await contestant(task, Arena(tools, in_workspace, stay, workspace))
            for path in task.artifacts:
                await asyncio.to_thread(workspace.copy_out, path, submission / Path(path).name)
    await asyncio.to_thread(verify, verifier_image, submission, verdict_dir, task.verifier_timeout_sec)
    verdict = Verdict.from_json(json.loads((verdict_dir / "verdict.json").read_text(encoding="utf-8")))
    return Result(played, verdict)


_going: set[tuple[asyncio.AbstractEventLoop, asyncio.Task[Any]]] = set()


def _to_the_end[T](work: Coroutine[Any, Any, T]) -> T:
    """`asyncio.run`, but `stop_all` can end it from another thread."""

    async def main() -> T:
        me = asyncio.current_task()
        if me is None:
            raise RuntimeError("a coroutine without a task")
        entry = (asyncio.get_running_loop(), me)
        _going.add(entry)
        try:
            return await work
        finally:
            _going.discard(entry)

    return asyncio.run(main())


def stop_all() -> bool:
    """Ends every attempt that is going on: the models stop, and the containers close. False if none was."""
    any_left = bool(_going)
    for loop, task in tuple(_going):
        with contextlib.suppress(RuntimeError):  # it has just ended by itself
            loop.call_soon_threadsafe(task.cancel)
    with contextlib.suppress(InfraError):
        end_gradings()
    return any_left


def check(task: Task) -> tuple[Verdict, Verdict]:
    """Grade the reference solution and an empty attempt."""
    with tempfile.TemporaryDirectory(prefix="cge-check-") as name:
        solved = _to_the_end(attempt(task, oracle, Path(name).resolve() / "oracle"))
        empty = _to_the_end(attempt(task, nothing, Path(name).resolve() / "nothing"))
    return solved.verdict, empty.verdict


def record_rollout(
    task: Task,
    lineup: Sequence[PlayerModel],
    runs: Path,
    contestant: Contestant | None = None,
    say: Callable[[str], None] | None = None,
) -> tuple[RolloutRecord, Path]:
    """Run the models and write the rollout folder. Infrastructure failures raise and record nothing.

    `contestant` replaces our own harnesses, for an agent that comes from outside. `say` hears now and then
    how far it is.
    """
    model = task.matchup(p.model for p in lineup)
    started = datetime.now(UTC)
    task_hash = task.hash()
    run_id = f"{started:%Y%m%dT%H%M%SZ}-{task.path.name}-{model}"
    output = (runs / run_id).resolve()
    output.mkdir(parents=True)
    clock = time.monotonic()
    try:
        result = _to_the_end(attempt(task, contestant or model_contestant(lineup, say), output))
    except asyncio.CancelledError:  # stopped by its owner
        shutil.rmtree(output, ignore_errors=True)
        raise
    if task.hash() != task_hash:
        raise InfraError("the task changed while it was being attempted; run it again")
    seconds = result.attempt.seconds
    replay = output / "verdict" / "replay.json"
    record = RolloutRecord(
        run_id=run_id,
        task=task.id,
        task_version=task.version,
        task_hash=task_hash,
        environment_version=task.environment_version(),
        model=model,
        effort=task.matchup(p.effort for p in lineup),
        started_at=started.isoformat(timespec="seconds"),
        duration_sec=round(seconds if seconds is not None else time.monotonic() - clock, 1),
        status=result.attempt.status,
        verdict=result.verdict,
        agents=result.attempt.usage,
        final_messages=tuple(plain(m) for m in result.attempt.final_messages),
        has_replay=replay.is_file(),
        players=tuple(lineup),
        harness=harness_label(lineup),
    )
    folder = output / "rollout"
    folder.mkdir()
    write_record(record, folder)
    for player, transcript in enumerate(result.attempt.transcripts):
        name = "transcript.jsonl" if task.players == 1 else f"transcript_player_{player + 1}.jsonl"
        (folder / name).write_text("".join(canonical_json(plain(e)) + "\n" for e in transcript), "utf-8")
    if replay.is_file():
        (folder / "replay.json").write_bytes(replay.read_bytes())
        frames = output / "verdict" / "frames"
        if frames.is_dir():
            shutil.copytree(frames, folder / "frames")
    shown = output / "verdict" / "shown"
    if shown.is_dir():
        shutil.copytree(shown, folder / "shown")
    pack(output / "submission", folder / SUBMISSION)
    return record, folder


def describe_outcome(record: RolloutRecord, task: Task) -> str:
    verdict = record.verdict
    if not task.competitive or not verdict.passed:
        return "PASS" if verdict.passed else "fail"
    if verdict.winner is None:
        return "DRAW"
    return f"WON BY PLAYER {verdict.winner + 1} ({record.players[verdict.winner].model})"


def _from_here(folder: Path) -> str:
    """Short for whoever stands in the repository, and in quotes if a space would cut it in two."""
    text = str(folder.relative_to(REPO) if folder.is_relative_to(REPO) else folder)
    return f'"{text}"' if " " in text else text


def finish_rollout(task: Task, record: RolloutRecord, folder: Path, *, post: bool) -> str:
    """What to tell the person, after posting the rollout next to its task if they asked for that."""
    lines = [
        f"{describe_outcome(record, task)} {task.id} {record.model} {record.duration_sec}s: "
        f"{record.verdict.summary}\n  {folder}"
    ]
    lines += story.after(record, task, folder)
    if folder.is_dir() and not (folder / SUBMISSION).is_file():
        lines.append(
            f"  NOTE: what the agent handed in has over {MAX_BYTES // 1024**2} MB, so it is not part "
            "of the rollout, and nobody else can grade it again"
        )
    if record.has_replay:
        lines.append(f"  watch it: uv run python -m core.cli replay {_from_here(folder)}")
    lines.append(f"  read it: uv run python -m core.cli read {_from_here(folder)}")
    step = ladder_step(task, 1 if record.verdict.passed else -1)
    if step:
        which = "next step up" if record.verdict.passed else "one step down"
        lines.append(f"  {which}: {step.path.name}. All steps: uv run python -m core.cli list ladder")
    elif not record.verdict.passed and ladder_step(task, 1):
        lines.append("  more for small models: uv run python -m core.cli list starter")
    if post:
        target = task.rollouts / record.model / record.run_id
        shutil.copytree(folder, target)
        try:
            seal.seal(task.environment_dir)
        except UsageError as error:
            lines.append(f"  NOTE: {error}")
        lines.append(f"  posted to {target.relative_to(REPO)}")
    return "\n".join(lines)


def _grade_again(task: Task, submission: Path, output: Path) -> Verdict:
    verify(build(task, "verifier"), submission, output, task.verifier_timeout_sec)
    return Verdict.from_json(json.loads((output / "verdict.json").read_text(encoding="utf-8")))


def _verdict_differences(ours: Verdict, theirs: Verdict) -> list[str]:
    """`theirs` is what a record claims."""
    pairs = [(name, getattr(ours, name), getattr(theirs, name)) for name in ("passed", "reward", "winner")]
    pairs.append(("summary", ours.summary, theirs.summary))
    pairs += [
        (f"metric {name}", ours.metrics.get(name), theirs.metrics.get(name))
        for name in sorted(ours.metrics.keys() | theirs.metrics.keys())
    ]
    found = [
        f"{name} is {one!r}, but the record says {other!r}" for name, one, other in pairs if one != other
    ]
    if ours.checks != theirs.checks:
        names = sorted({check.name for check in set(ours.checks) ^ set(theirs.checks)})
        found.append(f"the grader's checks are not those in the record: {', '.join(names) or 'their order'}")
    return found


def differences(posted: Path) -> list[str]:
    """Grade a posted attempt again, and say where the record claims something else. Changes nothing."""
    from core.rollouts import load_record

    folder = posted.resolve()
    record = load_record(folder)
    task = find_task(record.task)
    if not (folder / SUBMISSION).is_file():
        raise UsageError(
            f"there is no {SUBMISSION} in {posted}, so this attempt cannot be graded again. "
            "Attempts from before it was kept do not have one"
        )
    if record.task_hash != task.hash():
        raise UsageError(f"{task.id} has changed since this attempt, so its grader may not be the same")
    with tempfile.TemporaryDirectory(prefix="cge-regrade-") as name:
        submission, output = Path(name).resolve() / "submission", Path(name).resolve() / "verdict"
        unpack(folder / SUBMISSION, submission)
        output.mkdir()
        verdict = _grade_again(task, submission, output)
        found = _verdict_differences(verdict, record.verdict)
        ours, theirs = output / "replay.json", folder / "replay.json"
        if ours.is_file() != theirs.is_file():
            found.append("only one of the grader and the record has a replay")
        elif ours.is_file() and json.loads(ours.read_bytes()) != json.loads(theirs.read_bytes()):
            found.append("the replay is not the one that the grader makes")
    return found


def regrade(run: Path) -> RolloutRecord:
    """Grade a saved submission with the task's current grader. The attempt itself is not touched.

    Only valid when nothing but the grader changed: the agent must have seen the same task.
    """
    from core.rollouts import load_record

    folder = run.resolve() / "rollout"
    old = load_record(folder)
    task = find_task(old.task)
    with tempfile.TemporaryDirectory(prefix="cge-regrade-") as name:
        verdict = _grade_again(task, run.resolve() / "submission", Path(name).resolve())
    record = replace(
        old,
        task_version=task.version,
        task_hash=task.hash(),
        verdict=verdict,
        regraded_from=old.regraded_from or old.task_version,
    )
    write_record(record, folder)
    return record


def write_record(record: RolloutRecord, folder: Path) -> None:
    text = json.dumps(record.to_json(), indent=2, ensure_ascii=False) + "\n"
    (folder / "rollout.json").write_text(text, encoding="utf-8")
