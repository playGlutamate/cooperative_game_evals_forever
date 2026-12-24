"""What a playtest may cost, said before anything is spent. Always an estimate, and always called one."""

from __future__ import annotations

import json
from dataclasses import dataclass

from playtester.agents.interface import UsageError
from playtester.agents.session import Session

AS_OF = "10 December 2026"
CHARACTERS_PER_TOKEN = 3.5
PIXELS_PER_TOKEN = 28 * 28
SAID_PER_TURN = 300  # tokens that a model writes for one action, its thinking included. A guess
REVIEW_TOKENS = 1500


@dataclass(frozen=True, slots=True)
class Price:
    """Dollars for a million tokens. `cached` is for input that the server has seen a moment ago."""

    input: float
    output: float
    cached: float
    written: float  # input that is kept for the next request

    @property
    def free(self) -> bool:
        return not (self.input or self.output)


def _claude(put_in: float, out: float, cached: float) -> Price:
    return Price(put_in, out, cached, put_in * 1.25)


CLAUDE = {
    "claude-fable-5-2": _claude(8, 40, 0.20),
    "claude-opus-5-6": _claude(4, 20, 0.20),
    "claude-opus-5-5": _claude(4, 20, 0.20),
    "claude-opus-5": _claude(5, 25, 0.50),
    "claude-sonnet-5-6": _claude(2, 10, 0.10),
    "claude-sonnet-5-5": _claude(2, 10, 0.10),
    "claude-sonnet-5": _claude(2, 10, 0.20),
    "claude-haiku-5-5": _claude(0.10, 0.50, 0.01),
    "claude-haiku-4-5": _claude(1, 5, 0.10),
}
# The short names that Claude Code takes, and what they stand for.
SHORT = {
    "opus": "claude-opus-5-6",
    "sonnet": "claude-sonnet-5-6",
    "haiku": "claude-haiku-5-5",
    "fable": "claude-fable-5-2",
}
FREE = Price(0, 0, 0, 0)


def claude_price(model: str) -> Price | None:
    model = model.removesuffix("[1m]")
    return CLAUDE.get(SHORT.get(model, model))


def parse_price(text: str) -> Price:
    """`2.50/10`, or `free` for a server of your own."""
    if text.strip().lower() in ("free", "0"):
        return FREE
    put_in, slash, out = text.partition("/")
    try:
        if not slash:
            raise ValueError
        return own_price([float(put_in), float(out)])
    except ValueError:
        raise UsageError(
            f"the price {text!r} is not clear",
            "write dollars for a million tokens in and out, such as --price 2.50/10, or --price free",
        ) from None


def own_price(pair: list[float]) -> Price:
    if len(pair) != 2 or not all(0 <= p < 10_000 for p in pair):
        raise UsageError("a price has two numbers: dollars for a million tokens in, and out")
    # No discount for what is cached: we cannot know it, and too high is the safe side.
    return Price(pair[0], pair[1], pair[0], pair[0])


@dataclass(frozen=True, slots=True)
class Estimate:
    low: float
    high: float

    def __add__(self, other: Estimate) -> Estimate:
        return Estimate(self.low + other.low, self.high + other.high)


def estimate(session: Session, price: Price) -> Estimate:
    """Measured on the game's real first moment: its text, its picture and its actions."""
    tools = json.dumps([[t.name, t.description, t.schema] for t in session.tools])
    fixed = (len(tools) + len(session.prompt)) / CHARACTERS_PER_TOKEN + 500
    seen = len(session.last.text) / CHARACTERS_PER_TOKEN + 60
    if session.last.picture and session.size:
        seen += session.size[0] * session.size[1] / PIXELS_PER_TOKEN

    def cost(actions: int) -> float:
        step = seen + SAID_PER_TURN
        # Every turn sends all earlier ones again.
        again = actions * fixed + step * actions * (actions - 1) / 2
        new = fixed + actions * step
        out = actions * SAID_PER_TURN + REVIEW_TOKENS
        return (again * price.cached + new * price.written + out * price.output) / 1e6

    return Estimate(cost(max(1, session.limits.actions // 3)), 1.5 * cost(session.limits.actions))


def money(dollars: float) -> str:
    if dollars == 0:
        return "$0"
    if dollars < 0.01:
        return "less than $0.01"
    return f"${dollars:.2f}"
