"""`python -m core.cli --help`"""

from __future__ import annotations

import argparse
import io
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from contextlib import contextmanager
from http.server import HTTPServer
from pathlib import Path
from socketserver import TCPServer

from core import (
    cards,
    chart,
    doctor,
    gallery,
    listing,
    outside,
    play,
    records,
    replay,
    results,
    rollouts,
    scaffold,
    seal,
    site,
    story,
    tasks,
    training,
)
from core.affected import affected, changed_attempts, changed_files
from core.errors import InfraError, UsageError, suggest
from core.models import refuse_unknown_family
from core.probes import UnavailableError, probe_environment, probe_sandbox
from core.runner import (
    check,
    describe_outcome,
    differences,
    finish_rollout,
    record_rollout,
    regrade,
    stop_all,
)
from core.submissions import SUBMISSION
from core.tasks import REPO, Task, all_tasks, benchmark_tasks, find_task
from interfaces import Check
from playtester.ending import closes_games_on_sigterm

START = f"""New here? None of these need Docker, a key or an account:
  {doctor.CLI} doctor    what works on this machine and what is missing
  {doctor.CLI} replay    watch four agents solve a puzzle together
  {doctor.CLI} play      play that game yourself
  {doctor.CLI} list      every task, and what each one needs
  {doctor.CLI} gallery   see every game and start it from one page
  {doctor.CLI} record    beat a record, yourself or with your own agent
"""


def _select(name: str) -> list[Task]:
    if name == "all":
        return all_tasks()
    if (REPO / "benchmarks" / f"{name}.toml").is_file():
        return benchmark_tasks(name)
    return [find_task(name)]


def _say(text: str) -> None:
    """For people and agents who wait. Kept apart from the results, which go to standard output."""
    print(text, file=sys.stderr, flush=True)


@contextmanager
def _undisturbed() -> Iterator[None]:
    """`uv run` passes signals on, so each may come twice. The second must not cut the tidying short."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    before = {number: signal.signal(number, signal.SIG_IGN) for number in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


def _each[T](work: Callable[[Task], T], chosen: Sequence[Task], parallel: int) -> Iterator[T]:
    """The results as they come. Ctrl+C, or a time limit of whoever started us, ends what is going on.

    A model that goes on playing after Ctrl+C would cost its owner money for nothing.
    """
    pool = ThreadPoolExecutor(max_workers=parallel)
    waiting: set[Future[T]] = set()
    with closes_games_on_sigterm():
        try:
            for task in chosen:
                waiting.add(pool.submit(work, task))
            while waiting:
                # In short waits, because Windows shows Ctrl+C to Python only between them.
                done, waiting = wait(waiting, timeout=0.5, return_when=FIRST_COMPLETED)
                for one in done:
                    yield one.result()
        except (KeyboardInterrupt, SystemExit, GeneratorExit):
            # The last one if Ctrl+C came while the reader of these results was busy with one of them.
            with _undisturbed():
                _say("Stopping. What has not ended yet is not recorded.")
                pool.shutdown(wait=False, cancel_futures=True)
                waiting = {one for one in waiting if not one.cancelled()}
                # Again and again, because an attempt may be about to begin.
                while stop_all() or waiting:
                    waiting = wait(waiting, timeout=0.5).not_done if waiting else set()
                    time.sleep(0.05)
            raise
        finally:
            pool.shutdown(cancel_futures=True)


def _report(checks: list[Check]) -> bool:
    for item in checks:
        print(f"{'ok  ' if item.passed else 'FAIL'} {item.name} {item.detail}".rstrip())
    return all(c.passed for c in checks)


def cmd_probe(args: argparse.Namespace) -> bool:
    ok = True
    found = sorted(p.parent for p in tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml"))
    if args.game:
        names = [directory.parent.name for directory in found]
        if args.game not in names:
            raise UsageError(f"there is no game called {args.game!r}. {suggest(args.game, names)}")
        found = [directory for directory in found if directory.parent.name == args.game]
    for directory in found:
        print(directory.parent.relative_to(tasks.ENVIRONMENTS))
        ok &= _report(probe_environment(directory))
    if not args.no_docker and not args.game:
        try:
            doctor.require("check")
        except InfraError as error:
            raise InfraError(
                f"the games were probed, but not the sandbox: {error}\n"
                "To leave the sandbox out: probe --no-docker"
            ) from None
        ok &= _report(probe_sandbox())
    return ok


def cmd_check(args: argparse.Namespace) -> bool:
    def one(task: Task) -> list[Check]:
        name = task.path.name
        try:
            solved, empty = check(task)
        except (InfraError, OSError, ValueError, KeyError, TypeError) as error:
            # The engine has names of its own for each kind of trouble. Here it is one kind.
            kind = "InfraError" if isinstance(error, InfraError) else type(error).__name__
            return [Check(f"{name}: can be checked", passed=False, detail=f"{kind}: {error}")]
        return [
            Check(f"{name}: reference solution passes", solved.passed, solved.summary),
            Check(f"{name}: empty attempt fails", not empty.passed, empty.summary),
        ]

    ok = True
    left_out = {find_task(name).id for name in args.without}
    chosen = [task for task in _select(args.task) if task.id not in left_out]
    if args.changed_since:
        chosen, reason = affected(changed_files(args.changed_since), chosen)
        _say(f"Checking {reason}")
        if not chosen:
            return True
    # The longest first, so that none of them is still running alone at the end.
    chosen.sort(key=lambda task: -task.verifier_timeout_sec)
    doctor.require("check")
    _say("Building and running containers. The first time can take several minutes.")
    for checks in _each(one, chosen, args.parallel):
        ok &= _report(checks)
        sys.stdout.flush()
    return ok


def cmd_run(args: argparse.Namespace) -> bool:
    """Exit code says whether every run finished cleanly, not whether the model won."""
    chosen = _select(args.task)
    lineups = {task.id: task.lineup(args.model, args.effort) for task in chosen}
    refuse_unknown_family(args.model)
    doctor.require("run", {p.harness for lineup in lineups.values() for p in lineup})

    for task in chosen:
        limit = f"{task.agent_timeout_sec / 60:.0f} minutes"
        _say(
            f"{task.path.name} has started. The attempt can take up to {limit}. The first time, building its "
            "containers takes some minutes more. A line now and then says how far it is."
        )

    def one(task: Task) -> bool:
        try:
            record, folder = record_rollout(task, lineups[task.id], REPO / "runs", say=_say)
        except InfraError as error:
            print(f"INFRA {task.id}: {error}", file=sys.stderr)
            return False
        print(finish_rollout(task, record, folder, post=args.post), flush=True)
        return True

    return all(list(_each(one, chosen, args.parallel)))


def _ask_to_look(folder: Path, why: str) -> None:
    """On GitHub, shown on the pull request itself, because nobody opens the log of a job that passed."""
    text = f"{folder.parent.name}/{folder.name}: {why}"
    if os.environ.get("GITHUB_ACTIONS"):
        for letter in "%\r\n":
            text = text.replace(letter, f"%{ord(letter):02X}")
        print(f"::warning::{text}")
    else:
        print(f"look {text}")


def _grade_changed(since: str) -> bool:
    """Whether the graders confirm every posted attempt that changed since then."""
    folders = changed_attempts(changed_files(since))
    kept = [folder for folder in folders if (folder / SUBMISSION).is_file()]
    print(f"{len(folders)} posted attempts changed, and {len(kept)} of them can be graded again")
    if kept:
        doctor.require("check")
    refused = 0
    for folder in folders:
        if folder not in kept:
            _ask_to_look(folder, "it cannot be graded again, because what the agent handed in is not here")
            continue
        found = differences(folder)
        # A grader that runs the agent's program can differ from one time to the next, so a person must look.
        varies = find_task(rollouts.load_record(folder).task).kind == "workspace"
        word = "ok  " if not found else "look" if varies else "FAIL"
        print(f"{word} {folder.parent.name}/{folder.name}")
        for line in found:
            print(f"     {line}")
        if word == "look":
            _ask_to_look(folder, f"the grader disagrees with the record: {found[0]}")
        refused += word == "FAIL"
    return not refused


def cmd_regrade(args: argparse.Namespace) -> bool:
    if args.changed_since:
        if args.run_folder or not args.compare:
            raise UsageError("--changed-since goes with --compare, and without a folder")
        return _grade_changed(args.changed_since)
    if not args.run_folder:
        raise UsageError("which run? Give its folder")
    if args.compare:
        posted = next(
            (f for f in (args.run_folder, args.run_folder / "rollout") if (f / "rollout.json").is_file()),
            None,
        )
        if posted is None:
            raise UsageError(f"there is no rollout.json in {args.run_folder}")
        doctor.require("check")
        found = differences(posted)
        print("\n".join(found) or "The grader says exactly what the record says.")
        if found and find_task(rollouts.load_record(posted).task).kind == "workspace":
            print(
                "This does not have to mean that the record is wrong. If the grader runs a program that the "
                "agent wrote, the result can change with the speed of the machine and with chance. "
                "Grade it a few times."
            )
        return not found
    if not (args.run_folder / "rollout" / "rollout.json").is_file():
        raise UsageError(f"{args.run_folder} is not a saved run. They are the folders in runs/")
    doctor.require("check")
    record = regrade(args.run_folder)
    print(f"{describe_outcome(record, find_task(record.task))} {record.run_id}: {record.verdict.summary}")
    return True


def cmd_chart(args: argparse.Namespace) -> bool:
    args.output.write_text(chart.draw(rollouts.load_catalog(), args.model), encoding="utf-8")
    print(f"wrote {args.output}")
    return True


def _never_fail_to_print() -> None:
    """Output to a file on Windows may not know every letter. It then shows the letter's code."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")


def _serve_without_looking_up_names() -> None:
    """A web server of Python asks for this computer's full name first, which can take half a minute on a Mac.

    Our pages and games are all on 127.0.0.1, and nothing uses the name.
    """

    def bind(self: HTTPServer) -> None:
        TCPServer.server_bind(self)
        self.server_name, self.server_port = str(self.server_address[0]), int(self.server_address[1])

    HTTPServer.server_bind = bind  # type: ignore[assignment,method-assign]


def main() -> int:
    _never_fail_to_print()
    _serve_without_looking_up_names()
    parser = argparse.ArgumentParser(
        prog="python -m core.cli", epilog=START, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers()

    doctor.add_commands(commands)
    play.add_commands(commands)
    training.add_commands(commands)
    gallery.add_commands(commands)
    site.add_commands(commands)

    listing.add_commands(commands)

    probe = commands.add_parser("probe", help="check determinism and sandbox isolation")
    probe.add_argument("game", nargs="?", help="check only this game, without Docker")
    probe.add_argument("--no-docker", action="store_true", help="leave the sandbox out")
    probe.set_defaults(run=cmd_probe)

    checking = commands.add_parser(
        "check", help="the reference solution must pass and doing nothing must fail"
    )
    checking.add_argument("task", help="a task, a benchmark or `all`")
    checking.add_argument("--parallel", type=int, default=1, help="tasks at the same time; each uses one CPU")
    checking.add_argument(
        "--without", action="append", default=[], metavar="TASK", help="leave this task out"
    )
    checking.add_argument(
        "--changed-since",
        metavar="COMMIT",
        help="only tasks that can be affected by what changed since then, for example `main`",
    )
    checking.set_defaults(run=cmd_check)

    run = commands.add_parser("run", help="have a model attempt a task")
    run.add_argument("task", help="a task, a benchmark or `all`")
    run.add_argument(
        "--model",
        required=True,
        action="append",
        help="for example claude-opus-5-6. Give it once for everyone, or once per player, player 1 first",
    )
    run.add_argument(
        "--effort",
        action="append",
        default=[],
        choices=["default", "low", "medium", "high", "xhigh", "max"],
        help="once for everyone, or once per player",
    )
    run.add_argument("--parallel", type=int, default=1)
    run.add_argument("--post", action="store_true", help="copy the result into the task's rollouts folder")
    run.set_defaults(run=cmd_run)

    outside.add_commands(commands)
    scaffold.add_commands(commands)

    regrading = commands.add_parser("regrade", help="grade a saved run again after fixing a grader")
    regrading.add_argument(
        "run_folder", type=Path, nargs="?", help="a folder in runs/, or with --compare a posted one"
    )
    regrading.add_argument(
        "--compare",
        action="store_true",
        help="change nothing, and say where the record claims something else",
    )
    regrading.add_argument(
        "--changed-since",
        metavar="COMMIT",
        help="with --compare: every posted attempt that changed since then, for example `main`",
    )
    regrading.set_defaults(run=cmd_regrade)

    charting = commands.add_parser("chart", help="draw the posted results as an SVG")
    charting.add_argument("output", type=replay.output_file)
    charting.add_argument("--model", action="append", required=True, help="once per model, at most three")
    charting.set_defaults(run=cmd_chart)

    records.add_commands(commands)
    story.add_commands(commands)
    replay.add_commands(commands)
    cards.add_commands(commands)
    rollouts.add_commands(commands)
    seal.add_commands(commands)
    results.add_commands(commands)

    args = parser.parse_args()
    if "run" not in args:
        parser.print_help()
        return 0
    try:
        return 0 if args.run(args) else 1
    except KeyboardInterrupt:
        return 130
    except (UsageError, InfraError, UnavailableError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        # The reader left early, as `head` does. Python would complain again while closing stdout.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    sys.exit(main())
