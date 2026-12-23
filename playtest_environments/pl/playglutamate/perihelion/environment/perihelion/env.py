"""Perihelion as a `GameEnvironment`: aim, launch, and move on once a level is cleared."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from interfaces.environment import Action, GameEnvironment, Status, StepResult
from interfaces.serialization import JsonObject
from perihelion.physics import End, Flight, Level, fly, load_level

ENVIRONMENT_ID = "playglutamate/perihelion"
ENVIRONMENT_VERSION = "1.1.0"
ROOT = Path(__file__).resolve().parent.parent
LEVELS: tuple[Level, ...] = tuple(load_level(p) for p in sorted((ROOT / "levels").glob("*.json")))
START_ANGLE, START_POWER = 0.0, 50.0
AIM = {"left": (1.0, 0.0), "right": (-1.0, 0.0), "up": (0.0, 1.0), "down": (0.0, -1.0)}


@lru_cache(maxsize=64)
def flight(level: int, angle: float, power: float) -> Flight:
    return fly(LEVELS[level], angle, power)


def clean_aim(angle: object, power: object) -> tuple[float, float]:
    """Two decimals, the angle folded into 0 to 360, and an error for anything that is not a usable number."""
    for name, value in (("angle", angle), ("power", power)):
        # A limit on the size also refuses NaN, infinity, and whole numbers too large for a float.
        if isinstance(value, bool) or not isinstance(value, int | float) or not abs(value) <= 1000:
            raise ValueError(f"{name} must be an ordinary number")
    assert isinstance(angle, int | float) and isinstance(power, int | float)
    if abs(angle) > 360:
        raise ValueError("angle must be between -360 and 360")
    if not 0 <= power <= 100:
        raise ValueError("power must be between 0 and 100")
    # Rounded after folding, and folded again because 359.999 rounds to 360. Cleaning twice changes nothing.
    return round(float(angle) % 360.0, 2) % 360.0, round(float(power), 2)


class PerihelionEnv(GameEnvironment):
    def __init__(self, first_level: int = 1) -> None:
        if not 1 <= first_level <= len(LEVELS):
            raise ValueError(f"levels are numbered 1 to {len(LEVELS)}")
        self._first = first_level - 1
        self.reset()

    def reset(self, seed: int = 0) -> JsonObject:
        """The levels have no randomness, so the seed is accepted and ignored."""
        self._level = self._first
        self._angle, self._power = START_ANGLE, START_POWER
        self._launches: list[JsonObject] = []
        return self.state()

    def step(self, action: Action) -> StepResult:
        """A launch plays the whole flight. `angle` and `power` in its args replace the current aim."""
        if action.player != 0:
            raise ValueError(f"no player {action.player}")
        before = self.state()
        message = ""
        match action.name:
            case "launch":
                message = self._launch(action.args)
            case "next":
                if self._cleared() and self._level + 1 < len(LEVELS):
                    self._level += 1
                    self._angle, self._power = START_ANGLE, START_POWER
            case "restart":
                self.reset()
            case name if name in AIM:
                turn, push = AIM[name]
                power = min(100.0, max(0.0, self._power + push))
                self._angle, self._power = clean_aim((self._angle + turn) % 360.0, power)
            case name:
                raise ValueError(f"unknown action {name!r}")
        state = self.state()
        return StepResult(state, self.status(), state != before, message)

    def _launch(self, args: JsonObject) -> str:
        angle, power = clean_aim(args.get("angle", self._angle), args.get("power", self._power))
        if self._cleared():
            return "This level is already cleared."
        self._angle, self._power = angle, power
        result = flight(self._level, angle, power)
        self._launches.append(
            {
                "level": self._level + 1,
                "angle": angle,
                "power": power,
                "rings": [number for number, _ in result.rings],
                "end": result.end.value,
            }
        )
        return f"{len(result.rings)} of {len(LEVELS[self._level].rings)} rings, {result.end.value}"

    def _cleared(self) -> bool:
        last = self._launches[-1] if self._launches else None
        return last is not None and last["level"] == self._level + 1 and last["end"] == End.CLEARED.value

    def state(self) -> JsonObject:
        return {
            "level": self._level + 1,
            "angle": self._angle,
            "power": self._power,
            "launches": [{**launch, "rings": list(launch["rings"])} for launch in self._launches],
            "cleared": self._cleared(),
            "status": self.status().value,
        }

    def load_state(self, state: JsonObject) -> None:
        self._level = int(state["level"]) - 1
        self._angle, self._power = clean_aim(state["angle"], state["power"])
        self._launches = [{**launch, "rings": list(launch["rings"])} for launch in state["launches"]]

    def status(self) -> Status:
        return Status.WON if self._cleared() and self._level + 1 == len(LEVELS) else Status.PLAYING

    def action_names(self) -> tuple[str, ...]:
        return (*AIM, "launch", "next", "restart")

    def render_png(self) -> bytes:
        from perihelion.render import render_png

        return render_png(self.state())
