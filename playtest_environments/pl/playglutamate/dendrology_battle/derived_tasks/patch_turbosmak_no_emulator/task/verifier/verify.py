"""Grade a patched ROM: play the same battles on it, on the original and on our own patch."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Sequence
from pathlib import Path

import film
from battles import KNOCK_OUTS, SOLO, TOO_LATE, VERSUS, Battle
from compare import Comparer, KnockOut, Names, in_move_menu, new_text, sound_difference
from record import Run, Step, play, script
from submission import Refused, Submission, fetch

from interfaces import Check, Verdict

REFERENCE = Path(os.environ.get("REFERENCE", "/reference"))
ORIGINAL, PATCHED = REFERENCE / "dendrology_battle.gba", REFERENCE / "patched.gba"
SUBMITTED = Path("/submission/patched.gba")
VERDICT = Path("/verdict")

NEW = ("name_in_menu", "name_in_message", *KNOCK_OUTS)
# These hold for the original too, so they earn nothing and only cost when broken.
UNCHANGED = ("pine_falls_first", "other_moves_unchanged", "ginkgo_unchanged", "sound_unchanged")
SHOWN = "ko_later"
"""The replay shows the first battle of this check."""


class Findings:
    """The problems that each check found, and in how many battles it looked."""

    def __init__(self) -> None:
        self._problems: dict[str, list[str]] = {name: [] for name in (*NEW, *UNCHANGED)}
        self._battles = dict.fromkeys(self._problems, 0)

    def add(self, check: str, battle: Battle, problem: str) -> None:
        self._battles[check] += 1
        if problem:
            kind = "two players" if battle.versus else "solo"
            self._problems[check].append(f"{kind}, seed {battle.seed}: {problem}")

    def checks(self) -> list[Check]:
        return [self._check(name) for name in self._problems]

    def _check(self, name: str) -> Check:
        problems, battles = self._problems[name], self._battles[name]
        if problems:
            detail = f"{len(problems)} of {battles} battles are wrong; {problems[0]}"
            return Check(name, passed=False, detail=detail)
        return Check(name, passed=battles > 0, detail=f"{battles} battles")


class Grader:
    def __init__(self, submission: Submission) -> None:
        self._submission = submission
        self._findings = Findings()
        original, ours = (Names.of(_opening(rom, "AD")) for rom in (ORIGINAL, PATCHED))
        self._name = ours
        self._comparer = Comparer((original, ours))
        self._used = self._message()
        self.shown: tuple[Battle, list[Step]] | None = None

    def grade(self) -> list[Check]:
        for battle in SOLO:
            self._unchanged("other_moves_unchanged", battle)
        for battle in VERSUS:
            self._unchanged("ginkgo_unchanged", battle)
        for battle in TOO_LATE:
            self._unchanged("pine_falls_first", battle)
        for check, battles in KNOCK_OUTS.items():
            for battle in battles:
                self._knock_out(check, battle)
        return self._findings.checks()

    def _message(self) -> Run:
        """The text that says the move's new name: the one that the original does not have."""
        original, ours = (_opening(rom, "AA")[-1] for rom in (ORIGINAL, PATCHED))
        return new_text(original, ours)

    def _repeat(self, battle: Battle, expected: Sequence[Step], *, film: bool = False) -> list[Step]:
        letters = "".join(step.letter for step in expected)
        return self._submission.play(battle.seed, letters, versus=battle.versus, film=film)

    def _difference(self, expected: Sequence[Step], seen: Sequence[Step]) -> str:
        problem = self._comparer.difference(expected, seen)
        return self._submission.problem or problem if problem else ""

    def _unchanged(self, check: str, battle: Battle) -> None:
        expected = battle.record(ORIGINAL)
        seen = self._repeat(battle, expected)
        self._findings.add(check, battle, self._difference(expected, seen))
        self._findings.add("sound_unchanged", battle, sound_difference(expected, seen))
        menus = [theirs for ours, theirs in zip(expected, seen, strict=False) if in_move_menu(ours)]
        named = bool(menus) and all(self._name.shown_in(step.picture) for step in menus)
        self._findings.add("name_in_menu", battle, "" if named else "the menu does not say TURBOSMAK")

    def _knock_out(self, check: str, battle: Battle) -> None:
        expected = battle.record(PATCHED)
        filming = check == SHOWN and self.shown is None
        seen = self._repeat(battle, expected, film=filming)
        problem = self._difference(expected[:-1], seen[: len(expected) - 1])
        if not problem and len(seen) < len(expected):
            problem = self._submission.problem or "it broke off when the move was used"
        end = KnockOut(expected[-1], self._used, self._comparer)
        self._findings.add(check, battle, problem or end.problem(seen[-1]))
        named = len(seen) == len(expected) and end.named(seen[-1])
        self._findings.add("name_in_message", battle, "" if named else 'nothing says "used TURBOSMAK!"')
        if filming and seen:
            self.shown = battle, seen


def _opening(rom: Path, letters: str) -> list[Step]:
    return list(play(rom, 0, script(letters), versus=False))


def check_pin() -> None:
    """The battles and the patch fit one build of the ROM. With another, nothing is graded."""
    pinned = (REFERENCE / "rom.sha256").read_text(encoding="utf-8").split()[0]
    if hashlib.sha256(ORIGINAL.read_bytes()).hexdigest() != pinned:
        raise SystemExit("the environment's ROM is not the one this task was made for")


def grade(source: Path) -> tuple[Verdict, tuple[Battle, list[Step]] | None]:
    try:
        rom = fetch(source)
    except Refused as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    if rom == ORIGINAL.read_bytes():
        return Verdict(passed=False, reward=0.0, summary="patched.gba is the original, unchanged"), None
    submission = Submission(rom)
    try:
        grader = Grader(submission)
        return summarise(grader.grade()), grader.shown
    finally:
        submission.close()


def summarise(checks: list[Check]) -> Verdict:
    new = [check for check in checks if check.name in NEW]
    kept = all(check.passed for check in checks if check.name in UNCHANGED)
    done = sum(check.passed for check in new)
    failed = [check.name for check in checks if not check.passed]
    summary = f"{done} of {len(new)} parts of the change work"
    if failed:
        summary += f"; failed: {', '.join(failed)}"
    reward = round(done / len(new) * (1.0 if kept else 0.5), 4)
    return Verdict(not failed, reward, summary, tuple(checks))


def main() -> None:
    check_pin()
    verdict, shown = grade(SUBMITTED)
    if shown is not None:
        film.save(*shown, VERDICT)
    (VERDICT / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
