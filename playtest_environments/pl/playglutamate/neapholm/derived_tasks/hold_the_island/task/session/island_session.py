"""One island, played by orders in plain text."""

from __future__ import annotations

from island_rules import ISLAND_SEED, MAX_ORDERS, MAX_ORDERS_PER_CALL
from neapholm.engine import NAMES, NIGHTS, flood, name_of
from neapholm.env import Neapholm
from neapholm.text import RULES, describe

from core.session import GameSession, serve
from interfaces import Action, Status, TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject


def text(message: str, *, is_error: bool = False) -> ToolResult:
    return ToolResult((TextContent(message),), is_error=is_error)


def parse(order: object) -> Action | None:
    """`field D5`, `comb`, `sleep`. None if it cannot be read."""
    words = order.split() if isinstance(order, str) else []
    if len(words) == 1:
        return Action(words[0].lower())
    if len(words) == 2:
        return Action(words[0].lower(), args={"tile": words[1].upper()})
    return None


class IslandSession(GameSession):
    def __init__(self) -> None:
        self._game = Neapholm()
        self._game.reset(ISLAND_SEED)
        self._log: list[JsonObject] = []

    def tools(self) -> list[ToolSpec]:
        nothing: JsonObject = {"type": "object", "properties": {}}
        return [
            ToolSpec("rules", "Read the rules. Free.", nothing),
            ToolSpec("look", "Show the island, the stores and the tides to come. Free.", nothing),
            ToolSpec(
                "forecast",
                "Show which land a tide of this height would cover if it came now. Free.",
                {"type": "object", "properties": {"tide": {"type": "integer"}}, "required": ["tide"]},
            ),
            ToolSpec(
                "work",
                f"Give 1 to {MAX_ORDERS_PER_CALL} orders, done one after another, such as "
                '["fell D5", "comb", "sleep"]. They stop at the first order that is not possible. '
                "Then the island is shown.",
                {
                    "type": "object",
                    "properties": {
                        "orders": {
                            "type": "array",
                            "items": {"type": "string"},
                            "minItems": 1,
                            "maxItems": MAX_ORDERS_PER_CALL,
                        }
                    },
                    "required": ["orders"],
                },
            ),
        ]

    def call(self, call: ToolCall) -> ToolResult:
        match call.tool:
            case "rules":
                return text(RULES)
            case "look":
                return text(describe(self._game.island))
            case "forecast":
                return self._forecast(call.arguments.get("tide"))
            case "work":
                return self._work(call.arguments.get("orders"))
            case other:
                return text(f"There is no tool called {other!r}.", is_error=True)

    def export(self) -> JsonObject:
        return {"orders": self._log}

    def _forecast(self, tide: object) -> ToolResult:
        if type(tide) is not int or not 0 <= tide <= 10:
            return text("`tide` must be a whole number from 0 to 10.", is_error=True)
        tiles = self._game.island.tiles
        wet = flood(tiles, tide)
        land = [name_of(at) for at in NAMES.values() if at in wet and tiles[at].height > 0]
        return text(f"A tide of {tide} would cover this land now: {' '.join(land) or 'none'}")

    def _work(self, orders: object) -> ToolResult:
        if not isinstance(orders, list) or not 1 <= len(orders) <= MAX_ORDERS_PER_CALL:
            return text(
                f"Nothing was done: `orders` must be a list of 1 to {MAX_ORDERS_PER_CALL} orders.",
                is_error=True,
            )
        actions = [parse(order) for order in orders]
        done: list[str] = []
        for number, action in enumerate(actions):
            if self._game.status() is not Status.PLAYING:
                break
            if len(self._log) >= MAX_ORDERS:
                done.append("You have no orders left.")
                break
            day = self._game.island.night + 1
            result = None if action is None else self._game.step(action)
            if action is None or result is None or not result.changed:
                reason = result.message if result else 'Write an order as "job TILE", "comb" or "sleep".'
                done.append(f"Not possible: {str(orders[number])[:60]!r}. {reason}")
                done.append(f"The {len(orders) - number - 1} orders after it were not tried.")
                break
            self._log.append(action.to_json())
            if action.name == "sleep":
                done.append(f"Night {day} of {NIGHTS} passed. {result.message}".rstrip())
        return text("\n".join([*done, "", describe(self._game.island)]).strip())


if __name__ == "__main__":
    serve(IslandSession())
