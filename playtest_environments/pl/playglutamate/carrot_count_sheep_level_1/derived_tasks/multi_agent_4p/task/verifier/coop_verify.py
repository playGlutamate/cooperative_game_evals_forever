"""Replays the logged moves from the start with its own engine. Only a real win within the rules passes."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from carrot_count_sheep.engine import DIRECTIONS, Board, move
from carrot_count_sheep.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, board_to_json
from coop_rules import BUDGET, COLOURS, MESSAGE_LIMIT, PASS, PLAYERS, load_start

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
REWARD_PER_SHEEP = 0.25


class BadLogError(ValueError):
    """The log is unreadable or breaks a rule that the live session enforces."""


@dataclass(slots=True)
class Playback:
    board: Board = field(default_factory=load_start)
    turns: int = 0
    steps: list[ReplayStep] = field(default_factory=list)
    changed: Counter[int] = field(default_factory=Counter)
    sheep_moves: Counter[int] = field(default_factory=Counter)
    messages: Counter[int] = field(default_factory=Counter)
    gone: set[int] = field(default_factory=set)

    def status(self) -> Status:
        if self.board.won:
            return Status.WON
        return Status.LOST if self.board.lost or self.turns >= BUDGET else Status.PLAYING

    def play(self, entry: JsonValue) -> None:
        turn = self.turns
        if self.status() is not Status.PLAYING:
            raise BadLogError(f"entry {turn + 1} comes after the end of the game")
        if not isinstance(entry, dict):
            raise BadLogError(f"entry {turn + 1} is not an object")
        player, direction, message = entry.get("player"), entry.get("direction"), entry.get("message")
        if type(player) is not int or player != turn % PLAYERS:
            raise BadLogError(f"entry {turn + 1} is out of turn")
        if not isinstance(message, str) or len(message) > MESSAGE_LIMIT:
            raise BadLogError(f"entry {turn + 1} has a bad message")
        if direction == PASS:
            self.gone.add(player)
        elif not isinstance(direction, str) or direction not in DIRECTIONS:
            raise BadLogError(f"entry {turn + 1} has a bad direction")
        elif player in self.gone:
            raise BadLogError(f"entry {turn + 1} is by a player who had left")
        else:
            self._move(player, direction, message)
        self.turns += 1

    def _move(self, player: int, direction: str, message: str) -> None:
        before = self.board
        self.board = move(before, direction, player)
        self.changed[player] += self.board != before
        self.sheep_moves[player] += self.board.won or self.board.sheep != before.sheep
        self.messages[player] += bool(message)
        # Only real moves are replay steps: the environment has no action for a passed turn.
        state = {**board_to_json(self.board), "moves": len(self.steps) + 1}
        self.steps.append(ReplayStep(Action(direction, player), state, message))


def read_log(path: Path) -> list[JsonValue]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        raise BadLogError(f"no readable log: {type(error).__name__}") from error
    if not isinstance(data, dict) or not isinstance(data.get("log"), list):
        raise BadLogError("the log has the wrong shape")
    return list(data["log"])


def grade(path: Path) -> tuple[Verdict, Replay]:
    playback = Playback()
    initial = {**board_to_json(playback.board), "moves": 0}
    problem = ""
    try:
        for entry in read_log(path):
            playback.play(entry)
    except BadLogError as error:
        problem = str(error)
    board, used = playback.board, playback.turns
    passed = board.won and not problem
    if problem:
        reward, summary = 0.0, f"Invalid log: {problem}."
    elif passed:
        reward, summary = 1.0, f"Won in {used} of {BUDGET} moves."
    else:
        reward = REWARD_PER_SHEEP * len(board.penned)
        reason = "wrong sheep in the pen" if board.lost else "no win"
        summary = (
            f"Not solved ({reason}): {len(board.penned)} of {board.countdown} sheep penned, {used} moves."
        )
    checks = (
        Check("log_follows_the_rules", not problem, problem),
        Check("sheep_penned_in_order", not problem and board.next_needed == 0, f"{list(board.penned)}"),
        Check("carrot_entered_pen", passed),
    )
    per_player = range(PLAYERS)
    metrics: JsonObject = {
        "moves_used": used,
        "move_budget": BUDGET,
        "passed_turns": used - len(playback.steps),
        "sheep_penned": len(board.penned),
        "useful_moves_per_player": [playback.changed[p] for p in per_player],
        "sheep_moves_per_player": [playback.sheep_moves[p] for p in per_player],
        "wasted_moves": used - playback.changed.total(),
        "messages_sent": playback.messages.total(),
        "messages_per_player": [playback.messages[p] for p in per_player],
        "players_left_early": [p + 1 for p in sorted(playback.gone)],
    }
    meta: JsonObject = {"players": list(COLOURS), "move_budget": BUDGET}
    replay = Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(playback.steps), playback.status(), meta
    )
    return Verdict(passed, reward, summary, checks, metrics), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    for name, data in (("replay", replay.to_json()), ("verdict", verdict.to_json())):
        (OUTPUT / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
