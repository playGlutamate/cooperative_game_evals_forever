"""Plays the whole match again on its own console. The export holds no result: the winner is found here."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from dendrology_battle.emulator import HEIGHT, WIDTH, Emulator
from dendrology_battle.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION
from dendrology_battle.png import encode_png
from duel import BAD_CHOICES, PLAYERS, SEED, SIDES, STOPPED, Duel, IllegalChoiceError

from interfaces import Action, Check, Replay, ReplayStep, Verdict
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
# One picture in this many frames, and none that repeats the one before.
PICTURE_EVERY = 10


class BadExportError(ValueError):
    """The export is unreadable, or it is not a match that the live session could have played."""


@dataclass(frozen=True, slots=True)
class Turn:
    choices: tuple[str, ...]
    vigor_before: tuple[int, ...]
    vigor: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Forfeit:
    player: int
    reason: str


@dataclass(frozen=True, slots=True)
class Export:
    turns: tuple[Turn, ...]
    forfeit: Forfeit | None
    refused: tuple[int, ...]
    waiting_for: tuple[int, ...]


def _pair(value: JsonValue, kind: type, what: str) -> tuple[JsonValue, ...]:
    if not isinstance(value, list) or len(value) != PLAYERS or any(type(v) is not kind for v in value):
        raise BadExportError(f"{what} must be one {kind.__name__} per player")
    return tuple(value)


def parse(data: JsonValue) -> Export:
    try:
        if type(data["seed"]) is not int or data["seed"] != SEED:
            raise BadExportError("this is another battle: the seed is wrong")
        turns = tuple(
            Turn(
                _pair(t["choices"], str, "choices"),
                _pair(t["vigor_before"], int, "vigor_before"),
                _pair(t["vigor"], int, "vigor"),
            )
            for t in data["turns"]
        )
        forfeit = None
        if data["forfeit"] is not None:
            forfeit = Forfeit(data["forfeit"]["player"], data["forfeit"]["reason"])
            if type(forfeit.player) is not int or forfeit.player not in range(PLAYERS):
                raise BadExportError("a player who does not exist forfeited")
            if forfeit.reason not in (STOPPED, BAD_CHOICES):
                raise BadExportError("unknown reason for a forfeit")
        waiting = tuple(p for p in range(PLAYERS) if p in data["waiting_for"])
        return Export(turns, forfeit, _pair(data["refused_choices"], int, "refused_choices"), waiting)
    except (KeyError, TypeError, AttributeError) as error:
        raise BadExportError(f"the export is damaged: {error!r}") from error


@dataclass(slots=True)
class Recording:
    """Every console input as a replay step, with the pictures between them."""

    duel: Duel
    initial: JsonObject = field(init=False)
    steps: list[ReplayStep] = field(default_factory=list)
    stills: list[bytes] = field(default_factory=list)
    clips: list[list[bytes]] = field(default_factory=list)
    _clip: list[bytes] = field(default_factory=list)
    _frames: int = 0

    def __post_init__(self) -> None:
        self.initial = self.duel.game.state()
        self.stills.append(self.duel.game.picture())
        self.clips.append([])
        self.duel.game.on_frame = self._watch

    def _watch(self, emulator: Emulator) -> None:
        self._frames += 1
        if self._frames % PICTURE_EVERY == 0:
            picture = emulator.picture()
            if picture != (self._clip or self.stills)[-1]:
                self._clip.append(picture)

    def on_input(self, action: Action, choice: str) -> None:
        still = self.duel.game.picture()
        if self._clip and self._clip[-1] == still:
            self._clip.pop()
        self.steps.append(ReplayStep(action, self.duel.game.state(), choice))
        self.stills.append(still)
        self.clips.append(self._clip)
        self._clip = []

    def replay(self) -> Replay:
        return Replay(
            ENVIRONMENT_ID,
            ENVIRONMENT_VERSION,
            self.initial,
            tuple(self.steps),
            self.duel.game.status(),
            {"sides": list(SIDES)},
        )

    def save(self, output: Path) -> None:
        (output / "replay.json").write_text(json.dumps(self.replay().to_json()), encoding="utf-8")
        folder = output / "frames"
        folder.mkdir(exist_ok=True)
        for number, (still, clip) in enumerate(zip(self.stills, self.clips, strict=True)):
            (folder / f"{number:04}.png").write_bytes(encode_png(still, WIDTH, HEIGHT))
            for index, picture in enumerate(clip):
                (folder / f"{number:04}_{index:03}.png").write_bytes(encode_png(picture, WIDTH, HEIGHT))


def _vigor(duel: Duel) -> tuple[int, ...]:
    return tuple(int(duel.tree(p)["vigor"]) for p in range(PLAYERS))


def play(export: Export, duel: Duel, recording: Recording) -> None:
    for number, turn in enumerate(export.turns, 1):
        if duel.winner is not None:
            raise BadExportError(f"turn {number} comes after the end of the battle")
        before = _vigor(duel)
        try:
            duel.play(turn.choices, recording.on_input)
        except IllegalChoiceError as error:
            raise BadExportError(f"turn {number}: {error}") from error
        if (before, _vigor(duel)) != (turn.vigor_before, turn.vigor):
            raise BadExportError(f"turn {number} went differently here")
    if duel.winner is not None and export.forfeit:
        raise BadExportError("nobody can forfeit a battle that is over")


def _failed(check: str, detail: str) -> Verdict:
    return Verdict(
        passed=False, reward=0.0, summary=detail, checks=(Check(check, passed=False, detail=detail),)
    )


def judge(export: Export, duel: Duel) -> Verdict:
    valid = Check("the export is a legal match", passed=True)
    turns = len(export.turns)
    metrics: JsonObject = {
        "turns": turns,
        "vigor_left": list(_vigor(duel)),
        "choices": [dict(Counter(t.choices[p] for t in export.turns)) for p in range(PLAYERS)],
        "refused_choices": list(export.refused),
        "forfeit": None,
    }
    if export.forfeit:
        loser = export.forfeit.player
        winner = 1 - loser
        metrics["forfeit"] = {"player": loser, "reason": export.forfeit.reason}
        summary = (
            f"player {winner + 1} ({SIDES[winner]}) won by forfeit after {turns} turns: "
            f"player {loser + 1} ({SIDES[loser]}) {export.forfeit.reason}"
        )
    elif duel.winner is not None:
        winner = duel.winner
        summary = (
            f"player {winner + 1} ({SIDES[winner]}) won after {turns} turns "
            f"with {_vigor(duel)[winner]} Vigor left"
        )
    else:
        late = " and ".join(f"player {p + 1}" for p in export.waiting_for) or "nobody"
        detail = f"not finished after {turns} turns, waiting for {late}"
        checks = (valid, Check("the match is finished", passed=False, detail=detail))
        return Verdict(passed=False, reward=0.0, summary=detail, checks=checks, metrics=metrics)
    checks = (valid, Check("the match is finished", passed=True, detail=summary))
    return Verdict(passed=True, reward=1.0, summary=summary, checks=checks, metrics=metrics, winner=winner)


def verify(submission: Path, output: Path) -> Verdict:
    try:
        export = parse(json.loads(submission.read_text(encoding="utf-8")))
    except (OSError, ValueError, RecursionError) as error:
        return _failed("the export is a legal match", str(error))
    duel = Duel()
    recording = Recording(duel)
    try:
        play(export, duel, recording)
    except BadExportError as error:
        return _failed("the export is a legal match", str(error))
    recording.save(output)
    return judge(export, duel)


def main(arguments: Sequence[Path] = (SUBMISSION, OUTPUT)) -> None:
    submission, output = arguments
    verdict = verify(submission, output)
    (output / "verdict.json").write_text(json.dumps(verdict.to_json(), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
