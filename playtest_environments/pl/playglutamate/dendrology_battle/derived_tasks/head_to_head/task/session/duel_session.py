"""The live match. Each player chooses without knowing the other's choice, then both see the turn."""

from __future__ import annotations

import json

from duel import BAD_CHOICES, MAX_BAD_CHOICES, PLAYERS, ROOT, SEED, STOPPED, Duel
from move_texts import MOVE_TEXTS, ROOT_TEXT

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

TOOLS = [
    ToolSpec(
        "look",
        "See the battle: both trees, your options with their sap costs, and the turn number. Uses no turn.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "choose",
        "Choose what your tree does this turn. It cannot be taken back. Returns once both players have "
        "chosen and the turn has been played, with what happened and the new state of the battle.",
        {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": f"The name of one of your four moves, or {ROOT}.",
                }
            },
            "required": ["action"],
        },
    ),
]


def _say(text: str, **options: bool | str) -> ToolResult:
    return ToolResult((TextContent(text),), **options)  # type: ignore[arg-type]


class DuelSession(GameSession):
    def __init__(self) -> None:
        self._duel = Duel()
        self._turns: list[JsonObject] = []
        self._chosen: dict[int, str] = {}
        self._bad = [0] * PLAYERS
        self._refused = [0] * PLAYERS
        self._forfeit: JsonObject | None = None

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def call(self, call: ToolCall) -> ToolResult:
        if not 0 <= call.player < PLAYERS:
            return _say(f"There is no player {call.player + 1}.", is_error=True)
        match call.tool:
            case "look":
                return self._look(call.player)
            case "choose":
                return self._choose(call.player, call.arguments.get("action"))
            case other:
                return _say(f"There is no tool called {other!r}.", is_error=True)

    def leave(self, player: int) -> None:
        self._lose(player, STOPPED)

    def export(self) -> JsonObject:
        return {
            "seed": SEED,
            "turns": self._turns,
            "forfeit": self._forfeit,
            "waiting_for": [] if self._finished else [p for p in range(PLAYERS) if p not in self._chosen],
            "refused_choices": self._refused,
        }

    @property
    def _finished(self) -> bool:
        return self._forfeit is not None or self._duel.winner is not None

    def _lose(self, player: int, reason: str) -> None:
        if not self._finished:
            self._forfeit = {"player": player, "reason": reason}

    def _look(self, player: int) -> ToolResult:
        if self._finished:
            return _say(self._report(player))
        if player in self._chosen:
            return _say("Your choice is made.", wait=True)
        return _say(self._report(player))

    def _choose(self, player: int, action: object) -> ToolResult:
        if self._finished:
            return self._look(player)
        if player in self._chosen:
            return _say("You have already chosen for this turn.", is_error=True)
        options = self._duel.options(player)
        wanted = action.strip().casefold() if isinstance(action, str) else ""
        name = next((o for o in options if o.casefold() == wanted), None)
        if name is None or not options[name]:
            return self._refuse(player, options, name)
        self._bad[player] = 0
        self._chosen[player] = name
        if len(self._chosen) == PLAYERS:
            self._play()
        # The same answer to both, whoever chose first. The runner then waits for `look`.
        return _say(f"You chose {name}.", follow_up="look")

    def _refuse(self, player: int, options: dict[str, bool], name: str | None) -> ToolResult:
        """Speaks only of this player's own options, never of the opponent."""
        self._bad[player] += 1
        self._refused[player] += 1
        left = MAX_BAD_CHOICES - self._bad[player]
        if left <= 0:
            self._lose(player, BAD_CHOICES)
            return self._look(player)
        allowed = ", ".join(o for o, possible in options.items() if possible)
        problem = (
            "That is not one of your options." if name is None else f"You cannot choose {name} this turn."
        )
        return _say(
            f"{problem} Nothing was played. You can choose: {allowed}. "
            f"{left} more such mistakes in a row and you lose the match.",
            is_error=True,
        )

    def _play(self) -> None:
        choices = [self._chosen[p] for p in range(PLAYERS)]
        before = self._vigor()
        self._duel.play(choices)
        self._turns.append({"choices": choices, "vigor_before": before, "vigor": self._vigor()})
        self._chosen = {}

    def _vigor(self) -> list[int]:
        return [int(self._duel.tree(p)["vigor"]) for p in range(PLAYERS)]

    def _report(self, player: int) -> str:
        parts = [self._last_turn(player), self._result(player)]
        if not self._finished:
            parts += [
                f"It is turn {len(self._turns) + 1}. Choose your action.",
                json.dumps(self._state(player), indent=1),
            ]
        return "\n\n".join(p for p in parts if p)

    def _last_turn(self, player: int) -> str:
        if not self._turns:
            return ""
        turn, other = self._turns[-1], 1 - player
        lines = [
            f"{who} chose {turn['choices'][p]}. {whose} Vigor went from {turn['vigor_before'][p]} "
            f"to {turn['vigor'][p]}."
            for who, whose, p in (("You", "Your", player), ("Your opponent", "Their", other))
        ]
        return "\n".join([f"Turn {len(self._turns)}:", *lines])

    def _result(self, player: int) -> str:
        if self._forfeit:
            if self._forfeit["player"] == player:
                return f"The match is over. You LOST, because you {self._forfeit['reason']}."
            return f"The match is over. You WON: your opponent {self._forfeit['reason']}."
        if self._duel.winner is None:
            return ""
        return f"The match is over. You {'WON' if self._duel.winner == player else 'LOST'}."

    def _state(self, player: int) -> JsonObject:
        other = 1 - player
        options = self._duel.options(player)
        moves = [self._move(m) | {"allowed_now": options[m["name"]]} for m in self._duel.moves(player)]
        root = {"name": ROOT, "sap_cost": 0, "text": ROOT_TEXT, "allowed_now": options[ROOT]}
        return {
            "turn": len(self._turns) + 1,
            "you": self._duel.tree(player),
            "opponent": self._duel.tree(other),
            "your_options": [*moves, root],
            "opponent_moves": [self._move(m) for m in self._duel.moves(other)],
        }

    @staticmethod
    def _move(move: JsonObject) -> JsonObject:
        return {"name": move["name"], "sap_cost": move["sap_cost"], "text": MOVE_TEXTS[move["name"]]}


if __name__ == "__main__":
    serve(DuelSession())
