"""`python -m core.cli --help`"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from core import chart, doctor, play, replay, rollouts
from core.errors import InfraError, UsageError
from core.models import refuse_unknown_family
from core.probes import UnavailableError, probe_environment, probe_sandbox
from core.runner import check, record_rollout, regrade
from core.tasks import ENVIRONMENTS, REPO, Task, all_tasks, benchmark_tasks, find_task
from interfaces import Check, RolloutRecord

START = f"""New here? None of these need Docker, a key or an account:
  {doctor.CLI} doctor    what works on this machine and what is missing
  {doctor.CLI} replay    watch four agents solve a puzzle together
  {doctor.CLI} play      play that game yourself
"""


def _select(name: str) -> list[Task]:
    if name == "all":
        return all_tasks()
    if (REPO / "benchmarks" / f"{name}.toml").is_file():
        return benchmark_tasks(name)
    return [find_task(name)]


def _report(checks: list[Check]) -> bool:
    for item in checks:
        print(f"{'ok  ' if item.passed else 'FAIL'} {item.name} {item.detail}".rstrip())
    return all(c.passed for c in checks)


def cmd_list(args: argparse.Namespace) -> bool:
    for task in all_tasks():
        print(f"{task.id}  v{task.version}  {', '.join(task.capabilities)}")
    return True


def cmd_probe(args: argparse.Namespace) -> bool:
    ok = True
    for directory in sorted(p.parent for p in ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        print(directory.parent.relative_to(ENVIRONMENTS))
        ok &= _report(probe_environment(directory))
    if not args.no_docker:
        doctor.require("check")
        ok &= _report(probe_sandbox())
    return ok


def cmd_check(args: argparse.Namespace) -> bool:
    ok = True
    chosen = _select(args.task)
    doctor.require("check")
    for task in chosen:
        solved, empty = check(task)
        ok &= _report(
            [
                Check(f"{task.path.name}: reference solution passes", solved.passed, solved.summary),
                Check(f"{task.path.name}: empty attempt fails", not empty.passed, empty.summary),
            ]
        )
    return ok


def _outcome(record: RolloutRecord, task: Task) -> str:
    verdict = record.verdict
    if not task.competitive or not verdict.passed:
        return "PASS" if verdict.passed else "fail"
    if verdict.winner is None:
        return "DRAW"
    return f"WON BY PLAYER {verdict.winner + 1} ({record.players[verdict.winner].model})"


def cmd_run(args: argparse.Namespace) -> bool:
    """Exit code says whether every run finished cleanly, not whether the model won."""
    chosen = _select(args.task)
    lineups = {task.id: task.lineup(args.model, args.effort) for task in chosen}
    refuse_unknown_family(args.model)
    doctor.require("run", {p.harness for lineup in lineups.values() for p in lineup})

    def one(task: Task) -> bool:
        try:
            record, folder = record_rollout(task, lineups[task.id], REPO / "runs")
        except InfraError as error:
            print(f"INFRA {task.id}: {error}", file=sys.stderr)
            return False
        print(
            f"{_outcome(record, task)} {task.id} {record.model} {record.duration_sec}s: "
            f"{record.verdict.summary}\n  {folder}"
        )
        if args.post:
            target = task.rollouts / record.model / record.run_id
            shutil.copytree(folder, target)
            print(f"  posted to {target.relative_to(REPO)}")
        return True

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        return all(list(pool.map(one, chosen)))


def cmd_regrade(args: argparse.Namespace) -> bool:
    doctor.require("check")
    record = regrade(args.run_folder)
    print(f"{_outcome(record, find_task(record.task))} {record.run_id}: {record.verdict.summary}")
    return True


def cmd_chart(args: argparse.Namespace) -> bool:
    args.output.write_text(chart.draw(rollouts.load_catalog(), args.model), encoding="utf-8")
    print(f"wrote {args.output}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.cli", epilog=START, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers()

    doctor.add_commands(commands)
    play.add_commands(commands)

    listing = commands.add_parser("list", help="list every task")
    listing.set_defaults(run=cmd_list)

    probe = commands.add_parser("probe", help="check determinism and sandbox isolation")
    probe.add_argument("--no-docker", action="store_true")
    probe.set_defaults(run=cmd_probe)

    checking = commands.add_parser(
        "check", help="the reference solution must pass and doing nothing must fail"
    )
    checking.add_argument("task", help="a task, a benchmark or `all`")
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

    regrading = commands.add_parser("regrade", help="grade a saved run again after fixing a grader")
    regrading.add_argument("run_folder", type=Path, help="a folder in runs/")
    regrading.set_defaults(run=cmd_regrade)

    charting = commands.add_parser("chart", help="draw the posted results as an SVG")
    charting.add_argument("output", type=Path)
    charting.add_argument("--model", action="append", required=True, help="once per model, at most three")
    charting.set_defaults(run=cmd_chart)

    replay.add_commands(commands)
    rollouts.add_commands(commands)

    args = parser.parse_args()
    if "run" not in args:
        parser.print_help()
        return 0
    try:
        return 0 if args.run(args) else 1
    except (UsageError, InfraError, UnavailableError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        # The reader left early, as `head` does. Python would complain again while closing stdout.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    sys.exit(main())
