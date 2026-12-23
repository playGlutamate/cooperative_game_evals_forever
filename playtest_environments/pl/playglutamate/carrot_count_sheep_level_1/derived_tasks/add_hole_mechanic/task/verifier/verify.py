"""Grade a patched game and its new level. Submitted code runs only through `jail.py`."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path

import cases
import drawing
import level
from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, CarrotCountSheepEnv
from carrot_count_sheep.render import draw
from jail import GAME, JAIL, Player, Refused, install, level_file, same
from PIL import Image

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import canonical_json

SUBMISSION = Path("/submission/environment")
VERDICT = Path("/verdict")
# These hold before any work is done, so they earn nothing and only cost when broken.
UNCHANGED = ("level_1_unchanged", "pictures_unchanged")


def compare(name: str, asked: list[cases.Case], answers: list[object], problem: str) -> Check:
    wrong = [
        n
        for n, (case, answer) in enumerate(zip(asked, answers, strict=True))
        if not same(answer, case.expected)
    ]
    if not wrong:
        return Check(name, passed=True, detail=f"{len(asked)} of {len(asked)} cases agree")
    detail = f"{len(wrong)} of {len(asked)} cases differ"
    first = answers[wrong[0]]
    if isinstance(first, dict) and isinstance(first.get("error"), str):
        problem = first["error"][:200]
    return Check(name, passed=False, detail=f"{detail}; {problem}" if problem else detail)


def rule_checks(player: Player) -> list[Check]:
    examples, codes = cases.example_cases(), cases.code_cases()
    asked = [case for _, case in examples] + codes
    answers = player.answers([case.ask for case in asked])
    checks = []
    for name in dict.fromkeys(check for check, _ in examples):
        picked = [n for n, (check, _) in enumerate(examples) if check == name]
        checks.append(compare(name, [asked[n] for n in picked], [answers[n] for n in picked], player.problem))
    checks.append(compare("level_codes", codes, answers[len(examples) :], player.problem))
    return checks


def batch_check(player: Player, name: str, asked: list[cases.Case]) -> Check:
    return compare(name, asked, player.answers([case.ask for case in asked]), player.problem)


def drawing_checks(player: Player) -> list[Check]:
    with_holes, without = drawing.cases(drawing.WITH_HOLES), drawing.cases(drawing.WITHOUT_HOLES)
    # Separate runs, so a broken hole picture can't hide the pictures without holes.
    plain = player.answers(without)
    holes = player.answers(with_holes)
    hole_problem = drawing.holes_problem(holes)
    # A game that can't draw holes at all is judged on its other pictures alone.
    rest = drawing.rest_problem(plain, drawing.WITHOUT_HOLES)
    if not rest and all(isinstance(answer, list) for answer in holes):
        rest = drawing.rest_problem(holes, drawing.WITH_HOLES)
    return [
        Check("holes_drawn", not hole_problem, hole_problem),
        Check("pictures_unchanged", not rest, rest),
    ]


def web_check() -> Check:
    """Only a sign that the work was done: there is no browser here to run it."""
    path = GAME / "web" / "render.js"
    source = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    # A comment opens after a space, unlike the `/*` inside a regular expression.
    code = re.sub(r"(?<!\S)(/\*.*?\*/|//[^\n]*)", "", source, flags=re.DOTALL)
    # The name may follow a quote, a slash or a template placeholder: "hole", `${base}hole.png`.
    found = re.search(r"""\bhole\.png\b|["'`]hole["'`]""", code) and re.search(r"\bholes\b", code)
    return Check("web_mentions_holes", bool(found), "" if found else "render.js does not load or draw holes")


def level_checks(player: Player) -> tuple[list[Check], Replay | None]:
    names = ("level_solved", "level_needs_holes", "level_is_new", "level_plays_in_submission")
    try:
        delivered = level.read_level(GAME / "levels")
    except ValueError as error:
        return [Check(name, passed=False, detail=str(error)[:200]) for name in names], None
    solved = level.wins(delivered)
    if solved:
        needless = level.needless_holes(delivered.board)
    else:
        needless = "not checked, because the solution does not win"
    copied = level.is_level_1(delivered.board)
    lost = "" if solved else "the solution does not win"
    case = cases.play(delivered.text, delivered.solution)
    checks = [
        Check(names[0], solved, lost),
        Check(names[1], not needless, needless),
        Check(names[2], solved and not copied, "this is level 1" if copied else lost),
    ]
    if solved:
        checks.append(batch_check(player, names[3], [case]))
    else:
        checks.append(Check(names[3], passed=False, detail=lost))
    return checks, replay(delivered)


def replay(delivered: level.Delivered) -> Replay:
    env = CarrotCountSheepEnv(Path(f"{JAIL}{level_file(delivered.text)}"))
    start, steps = env.view(), []
    for name, _ in delivered.solution:
        if env.status() is not Status.PLAYING:
            break
        action = Action(name)
        env.step(action)
        steps.append(ReplayStep(action, env.view()))
    # The shipped game has no holes, so it cannot play this again. `save_frames` keeps the pictures.
    return Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, start, tuple(steps), env.status(), {"resimulate": False}
    )


def save_frames(recording: Replay) -> None:
    """The viewer uses the shipped game's drawing code, which knows nothing about holes."""
    folder = VERDICT / "frames"
    folder.mkdir()
    states = (recording.initial_state, *(step.state for step in recording.steps))
    for number, state in enumerate(states):
        picture = draw(state).convert("RGB")
        small = picture.resize((picture.width // 2, picture.height // 2), Image.Resampling.LANCZOS)
        small.quantize(64, dither=Image.Dither.NONE).save(folder / f"{number:04}.png", optimize=True)


def grade() -> tuple[Verdict, Replay | None]:
    try:
        install(SUBMISSION)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    player = Player()
    batches: list[tuple[str, Callable[[], list[cases.Case]]]] = [
        ("random_boards", lambda: cases.random_cases(400, 25, undo=False)),
        ("undo_and_restart", lambda: cases.random_cases(60, 30, undo=True)),
        ("load_state", cases.load_cases),
        ("level_1_unchanged", cases.level_1_cases),
    ]
    checks = rule_checks(player)
    checks += [batch_check(player, name, build()) for name, build in batches]
    checks += drawing_checks(player)
    checks.append(web_check())
    extra, recording = level_checks(player)
    checks += extra
    return summarise(checks), recording


def summarise(checks: list[Check]) -> Verdict:
    new = [check for check in checks if check.name not in UNCHANGED]
    kept = all(check.passed for check in checks if check.name in UNCHANGED)
    done = sum(check.passed for check in new)
    failed = [check.name for check in checks if not check.passed]
    summary = f"{done} of {len(new)} new features work"
    if failed:
        summary += f"; failed: {', '.join(failed)}"
    reward = round(done / len(new) * (1.0 if kept else 0.5), 4)
    return Verdict(not failed, reward, summary, tuple(checks))


def main() -> None:
    verdict, recording = grade()
    if recording is not None:
        (VERDICT / "replay.json").write_text(canonical_json(recording.to_json()), encoding="utf-8")
        save_frames(recording)
    (VERDICT / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
