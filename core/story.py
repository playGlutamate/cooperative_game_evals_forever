"""What happened in an attempt, in words: every step for `core.cli read`, and why it ended.

A model that stops at once and a server that is set up wrongly give the same score. The notes here tell them
apart. They are for the person: the model never sees them.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path

from core.errors import UsageError
from core.harness import SHRANK
from core.rollouts import load_catalog, load_record
from core.tasks import REPO, Task, find_task
from interfaces import AgentUsage, RolloutRecord
from interfaces.serialization import JsonObject

RUNS = REPO / "runs"
LINES, WIDTH = 12, 160  # how much of one text is shown without --all
WORDS = 160
ITSELF = "The model stopped by itself"
REFUSED = "Nothing was done:"
# How models write a tool call when their server does not turn it into a real one.
WRITTEN = re.compile(
    r"<tool_call>|<function[=_]|<\|python_tag\|>|\[TOOL_CALLS\]"
    r"|\"name\"\s*:\s*\"[^\"]+\"\s*,\s*\"(?:arguments|parameters)\"\s*:"
)
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
SEE = "see docs/models.md"
NO_TOOL = (
    "a model used no tool at all, so this may not be a real attempt. "
    f"Its server may not support tool calls: {SEE}"
)


def transcripts(folder: Path) -> list[list[JsonObject]]:
    """One list of messages and calls for each player."""
    files = sorted(folder.glob("transcript*.jsonl"), key=lambda p: (len(p.name), p.name))
    return [[json.loads(line) for line in f.read_text("utf-8").split("\n") if line] for f in files]


def _texts(event: JsonObject) -> str:
    content = event.get("content") or ()
    return "\n".join(c["text"] if c.get("type") == "text" else "[a picture]" for c in content)


def ended(record: RolloutRecord, task: Task, used: AgentUsage, events: Sequence[JsonObject]) -> str:
    """Why this player's attempt ended, and how far it got."""
    calls = f"{used.tool_calls} tool call{'' if used.tool_calls == 1 else 's'}"
    far = f"after {used.turns} of {task.max_turns} turns and {calls}"
    if record.status == "timeout":
        return f"The time was up {far}"
    if events and str(events[-1].get("text")).startswith("Stopped:"):
        return f"The model's context was full {far}. Perhaps the server can give it a longer one: {SEE}"
    if used.turns >= task.max_turns:
        return f"All {task.max_turns} turns were used, with {calls}"
    return f"{ITSELF} {far}"


def notes(events: Sequence[JsonObject], why: str) -> list[str]:
    """What looks like a problem of the server or of the calls, and not of the task."""
    found = []
    answers = [e for e in events if e.get("role") == "tool"]
    spoken = [e for e in events if e.get("role") in ("assistant", "tool")]
    if WRITTEN.search(_last_words(events)):
        found.append(
            "its last message holds a tool call written as text, which does nothing. "
            f"The server has to turn such text into tool calls: {SEE}"
        )
    elif not answers:
        found.append(NO_TOOL)
    elif spoken[-1] is answers[-1] and why.startswith(ITSELF):
        found.append("its last answer was empty. The server may allow too few tokens for one answer")
    if any(e.get("role") == "harness" and e.get("text") == SHRANK for e in events):
        found.append(f"the server may have cut off the beginning of the conversation: {SEE}")
    refused = [e for e in answers if e.get("is_error") and _texts(e).startswith(REFUSED)]
    if len(refused) >= 3 and 4 * len(refused) >= len(answers):
        found.append(
            f"{len(refused)} of {len(answers)} tool calls were malformed and never reached the task. "
            f"The last one: {_texts(refused[-1]).removeprefix(REFUSED).strip()}"
        )
    return found


def _last_words(events: Sequence[JsonObject]) -> str:
    """What the model said at the end, if that was not a call."""
    spoken = [e for e in events if e.get("role") in ("assistant", "tool")]
    return str(spoken[-1].get("text", "")) if spoken else ""


def after(record: RolloutRecord, task: Task, folder: Path) -> list[str]:
    """The lines below a result."""
    lines = []
    players = transcripts(folder) if folder.is_dir() else []
    for number, used in enumerate(record.agents):
        who = f"Player {number + 1}: " if len(record.agents) > 1 else ""
        events = players[number] if number < len(players) else []
        why = ended(record, task, used, events)
        lines.append(f"  {who}{why}.")
        words = " ".join(CONTROL.sub(" ", _last_words(events)).split())
        if words and why.startswith(ITSELF) and not record.verdict.passed:
            lines.append(f'  Its last words: "{words[:WORDS]}{"..." if len(words) > WORDS else ""}"')
        found = notes(events, why) if events else [] if used.tool_calls else [NO_TOOL]
        lines += [f"  NOTE: {who}{note}" for note in found]
    return lines


# --- `core.cli read` ---------------------------------------------------------------------------------------


def _short(text: str, *, whole: bool) -> Iterator[str]:
    # What a model writes may hold codes that a terminal obeys.
    lines = CONTROL.sub("\ufffd", text.replace("\r\n", "\n").expandtabs(4)).strip("\n").split("\n")
    for line in lines if whole else lines[:LINES]:
        cut = not whole and len(line) > WIDTH
        yield line[:WIDTH] + (f" [and {len(line) - WIDTH:,} more characters]" if cut else "")
    if not whole and len(lines) > LINES:
        yield f"[and {len(lines) - LINES:,} more lines]"


def _call(event: JsonObject) -> str:
    arguments = event.get("arguments") or {}
    if set(arguments) == {"command"}:
        return str(arguments["command"])
    return json.dumps(arguments, ensure_ascii=False) if arguments else ""


def tell(events: Sequence[JsonObject], *, whole: bool = False) -> Iterator[str]:
    """Every message, call and answer of one player."""
    for event in events:
        match event.get("role"):
            case "user":
                head, text = "TASK", str(event.get("text", ""))
            case "assistant" if "tool" in event:
                head, text = f"CALLS {event['tool']}", _call(event)
            case "assistant":
                head, text = "SAYS", str(event.get("text", ""))
            case "tool":
                head, text = "GETS AN ERROR" if event.get("is_error") else "GETS", _texts(event)
            case _:
                head, text = "NOTE", str(event.get("text", ""))
        yield CONTROL.sub("\ufffd", head)
        yield from (f"    {line}" for line in _short(text, whole=whole))


def find(name: str | None) -> Path:
    """The folder with the record: as given, or the newest attempt of your own, or the newest posted one."""
    if name:
        for folder in (Path(name), Path(name) / "rollout", RUNS / name / "rollout"):
            if (folder / "rollout.json").is_file():
                return folder
    task = find_task(name) if name else None
    mine = []
    for file in RUNS.glob("*/rollout/rollout.json"):
        try:
            record = load_record(file.parent)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if task is None or record.task == task.id:
            mine.append((record.started_at, file.parent))
    if mine:
        return max(mine)[1]
    if task is None:
        raise UsageError("you have no attempt of your own yet. Name a task to read a posted one")
    posted = load_catalog().select(task=task.id).rollouts
    if not posted:
        raise UsageError(f"there is no attempt at {task.path.name} yet, of your own or posted")
    return max(posted, key=lambda r: r.record.started_at).path


def cmd_read(args: argparse.Namespace) -> bool:
    folder = find(args.attempt)
    record = load_record(folder)
    task = find_task(record.task)
    players = transcripts(folder)
    for number, events in enumerate(players):
        if len(players) > 1:
            print(f"--- Player {number + 1} ---")
        print("\n".join(tell(events, whole=args.all)))
    print(
        f"\n{'PASS' if record.verdict.passed else 'fail'} {task.path.name} by {record.model}: "
        f"{record.verdict.summary}"
    )
    print("\n".join([*after(record, task, folder), f"  {folder}"]))
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    read = commands.add_parser("read", help="read an attempt as text: every step, and why it ended")
    read.add_argument("attempt", nargs="?", help="a rollout folder or a task. Default: your newest attempt")
    read.add_argument("--all", action="store_true", help="show long texts whole")
    read.set_defaults(run=cmd_read)
