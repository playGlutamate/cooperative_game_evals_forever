"""Replays the logged orders from the start with its own engine. Only a real escape passes."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from crew_rules import IDLE, MESSAGE_LIMIT, NAMES, PLAYERS
from hush.engine import AIR, HULL, Mood, Outcome, distance
from hush.env import ENVIRONMENT_ID, ENVIRONMENT_VERSION, ORDERS, STATIONS, HushEnv

from interfaces import Action, Check, Replay, ReplayStep, Status, Verdict
from interfaces.serialization import JsonObject, JsonValue

SUBMISSION = Path("/submission/session.json")
OUTPUT = Path("/verdict")
REWARD_PER_DIVER = 0.2


class BadLogError(ValueError):
    """The log is unreadable or breaks a rule that the live session enforces."""


@dataclass(slots=True)
class Playback:
    env: HushEnv = field(default_factory=HushEnv)
    steps: list[ReplayStep] = field(default_factory=list)
    orders: Counter[str] = field(default_factory=Counter)
    messages: Counter[int] = field(default_factory=Counter)
    events: Counter[str] = field(default_factory=Counter)
    gone: set[int] = field(default_factory=set)
    closest: int | None = None

    def play(self, entry: JsonValue) -> None:
        number = len(self.steps) + 1
        if not isinstance(entry, dict):
            raise BadLogError(f"entry {number} is not an object")
        if self.env.status() is not Status.PLAYING:
            raise BadLogError(f"entry {number} comes after the end of the dive")
        player, name, args = entry.get("player"), entry.get("name"), entry.get("args")
        message, idle = entry.get("message"), entry.get("idle")
        station = self.env.dive.station
        if type(player) is not int or not 0 <= player < PLAYERS or STATIONS[player] is not station:
            raise BadLogError(f"entry {number} is out of turn")
        if not isinstance(name, str) or name not in ORDERS[station] or not isinstance(args, dict):
            raise BadLogError(f"entry {number} is not an order of that station")
        if not isinstance(message, str) or len(message) > MESSAGE_LIMIT or type(idle) is not bool:
            raise BadLogError(f"entry {number} has a bad message")
        if idle and (name != IDLE[station] or args):
            raise BadLogError(f"entry {number} gives a real order for a player who had left")
        if not idle and player in self.gone:
            raise BadLogError(f"entry {number} is by a player who had left")
        action = Action(name, player, args)
        result = self.env.step(action)
        if not result.changed:
            raise BadLogError(f"entry {number} was refused: {result.message}")
        if idle:
            self.gone.add(player)
        self.steps.append(ReplayStep(action, result.state, message))
        self.orders[name] += 1
        self.messages[player] += bool(message)
        if name == "steer":
            self._look_back()

    def _look_back(self) -> None:
        dive = self.env.dive
        self.events.update(dive.events)
        if dive.mood is not Mood.ASLEEP:
            now = distance(dive.sub, dive.beast)
            self.closest = now if self.closest is None else min(self.closest, now)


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
    initial = playback.env.state()
    problem = ""
    try:
        for entry in read_log(path):
            playback.play(entry)
    except BadLogError as error:
        problem = str(error)
    dive = playback.env.dive
    rounds, divers = AIR - dive.air, len(playback.env.level.divers)
    passed = dive.outcome is Outcome.WON and not problem
    if problem:
        reward, summary = 0.0, f"Invalid log: {problem}."
    elif passed:
        bites = HULL - dive.hull
        damage = "without a scratch" if not bites else "with teeth marks in the hull"
        reward, summary = 1.0, f"Escaped with all {divers} divers in {rounds} of {AIR} rounds, {damage}."
    else:
        reward = REWARD_PER_DIVER * dive.rescued
        reason = {Outcome.SUNK: "sunk by the beast", Outcome.NO_AIR: "out of air"}.get(
            dive.outcome, "no escape"
        )
        summary = f"Lost ({reason}): {dive.rescued} of {divers} divers aboard after {rounds} rounds."
    checks = (
        Check("log_follows_the_rules", not problem, problem),
        Check("all_divers_aboard", not problem and dive.rescued == divers, f"{dive.rescued} of {divers}"),
        Check("escaped", passed),
    )
    metrics: JsonObject = {
        "rounds": rounds,
        "round_limit": AIR,
        "divers_rescued": dive.rescued,
        "bites": playback.events["bite"],
        "bumps": playback.events["bump"],
        "pings": playback.orders["ping"],
        "decoys_fired": sum(n for name, n in playback.orders.items() if name.startswith("decoy_")),
        "battery_left": dive.battery,
        "closest_to_the_waking_beast": playback.closest,
        "messages_per_player": [playback.messages[p] for p in range(PLAYERS)],
        "players_left_early": [p + 1 for p in sorted(playback.gone)],
    }
    meta: JsonObject = {"players": list(NAMES.values()), "round_limit": AIR}
    replay = Replay(
        ENVIRONMENT_ID, ENVIRONMENT_VERSION, initial, tuple(playback.steps), playback.env.status(), meta
    )
    return Verdict(passed, reward, summary, checks, metrics), replay


def main() -> None:
    verdict, replay = grade(SUBMISSION)
    for name, data in (("replay", replay.to_json()), ("verdict", verdict.to_json())):
        (OUTPUT / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
