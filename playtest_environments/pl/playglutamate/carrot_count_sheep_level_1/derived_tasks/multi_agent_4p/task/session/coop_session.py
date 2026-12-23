"""The live game: four players, one board, strict turns, and a message with every move."""

from __future__ import annotations

from carrot_count_sheep.engine import DIRECTIONS, move
from coop_rules import BUDGET, COLOURS, LEGEND, MESSAGE_LIMIT, PASS, PLAYERS, board_text, load_start

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

TOOLS = [
    ToolSpec(
        "wait_for_turn",
        "Wait until it is your turn, then see the board, the moves left and every message since your last "
        "turn. Uses no move. Returns the final result if the game has ended. " + LEGEND,
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "take_turn",
        "Move your carrot one tile and send one message to the other three players. Only works on your turn. "
        "It then waits, and returns what you see at your next turn, or the final result.",
        {
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": list(DIRECTIONS)},
                "message": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MESSAGE_LIMIT,
                    "description": f"Sent to all other players. At most {MESSAGE_LIMIT} characters.",
                },
            },
            "required": ["direction", "message"],
        },
    ),
]


def _refuse(text: str, follow_up: str | None = None) -> ToolResult:
    return ToolResult((TextContent(text),), is_error=True, follow_up=follow_up)


class CoopSession(GameSession):
    def __init__(self) -> None:
        self._board = load_start()
        self._log: list[JsonObject] = []
        self._gone: set[int] = set()

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def call(self, call: ToolCall) -> ToolResult:
        if not 0 <= call.player < PLAYERS:
            return _refuse(f"There is no player {call.player + 1}.")
        match call.tool:
            case "wait_for_turn":
                return self._look(call.player)
            case "take_turn":
                return self._take_turn(call.player, call.arguments)
            case other:
                return _refuse(f"There is no tool called {other!r}.")

    def leave(self, player: int) -> None:
        """The player's remaining turns become passes. They still use the budget, so the game always ends."""
        self._gone.add(player)
        self._pass_for_the_gone()

    def export(self) -> JsonObject:
        return {"log": self._log}

    @property
    def _current(self) -> int:
        return len(self._log) % PLAYERS

    @property
    def _finished(self) -> bool:
        return self._board.won or self._board.lost or len(self._log) >= BUDGET

    def _look(self, player: int) -> ToolResult:
        if not self._finished and player != self._current:
            return ToolResult((TextContent("Waiting for the other players."),), wait=True)
        text = self._result() if self._finished else self._turn(player)
        return ToolResult((TextContent(f"{text}\n\n{self._news(player)}\n\n{board_text(self._board)}"),))

    def _take_turn(self, player: int, arguments: JsonObject) -> ToolResult:
        if self._finished:
            return self._look(player)
        if player in self._gone:
            return _refuse("You have left the game.")
        if player != self._current:
            # Playing it later would be a move on a board this player has not seen.
            return _refuse("It was not your turn, so nothing was played or sent.", "wait_for_turn")
        direction, message = arguments.get("direction"), arguments.get("message")
        if not isinstance(direction, str) or direction not in DIRECTIONS:
            return _refuse(f"direction must be one of {', '.join(DIRECTIONS)}. No move was used.")
        if not isinstance(message, str) or not message.strip():
            return _refuse("message must not be empty. No move was used.")
        if len(message) > MESSAGE_LIMIT:
            return _refuse(
                f"message has {len(message)} characters; the limit is {MESSAGE_LIMIT}. No move was used."
            )
        before = self._board
        self._board = move(before, direction, player)
        self._record(player, direction, message.strip())
        self._pass_for_the_gone()
        outcome = "changed nothing" if self._board == before else "was played"
        return ToolResult((TextContent(f"Your move {direction} {outcome}."),), follow_up="wait_for_turn")

    def _record(self, player: int, direction: str, message: str) -> None:
        self._log.append({"player": player, "direction": direction, "message": message})

    def _pass_for_the_gone(self) -> None:
        while not self._finished and self._current in self._gone:
            self._record(self._current, PASS, "")

    def _turn(self, player: int) -> str:
        left = BUDGET - len(self._log)
        return (
            f"It is your turn, player {player + 1} ({COLOURS[player]}, C{player + 1}). "
            f"This is move {len(self._log) + 1} of {BUDGET}; {left} left for the team including this one.\n"
            f"{self._pen()}"
        )

    def _pen(self) -> str:
        if self._board.next_needed:
            return f"The pen now needs sheep {self._board.next_needed}."
        return "Every sheep is in the pen. Any carrot can win by walking into it."

    def _result(self) -> str:
        if self._board.won:
            return f"The game is over. Your team WON after {len(self._log)} moves."
        if self._board.lost:
            return "The game is over. Your team LOST: the wrong sheep went into the pen."
        return f"The game is over. Your team LOST: all {BUDGET} moves are used."

    def _news(self, player: int) -> str:
        """Everything since this player's own last move, however often they ask."""
        mine = [i for i, entry in enumerate(self._log) if entry["player"] == player]
        recent = self._log[mine[-1] + 1 if mine else 0 :]
        lines = [
            f"- Player {e['player'] + 1} ({COLOURS[e['player']]}) has left the game, so it was passed."
            if e["direction"] == PASS
            else f"- Player {e['player'] + 1} ({COLOURS[e['player']]}) moved {e['direction']}: {e['message']}"
            for e in recent
        ]
        return "\n".join(["Since your last turn:", *(lines or ["- nothing yet"])])


if __name__ == "__main__":
    serve(CoopSession())
