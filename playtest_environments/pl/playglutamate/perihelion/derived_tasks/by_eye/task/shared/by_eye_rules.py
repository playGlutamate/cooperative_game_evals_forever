"""What the live session and the verifier must agree on."""

from __future__ import annotations

from perihelion.env import PerihelionEnv

from interfaces import Action, StepResult

LAUNCH_BUDGET = 40


def play(env: PerihelionEnv, angle: object, power: object) -> StepResult:
    """One launch. Raises ValueError, and changes nothing, if the aim is not usable."""
    return env.step(Action("launch", args={"angle": angle, "power": power}))


def move_on(env: PerihelionEnv) -> bool:
    """Opens the next level if this one is cleared."""
    return env.step(Action("next")).changed
