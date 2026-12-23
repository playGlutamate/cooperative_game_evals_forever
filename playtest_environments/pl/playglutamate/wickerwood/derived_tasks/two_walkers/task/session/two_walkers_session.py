"""One live run for two agents. Each sees their own view, and hears the other only through short messages."""

from __future__ import annotations

from two_walkers_rules import (
    FIGHTS,
    IN_SEASON,
    KEEPER,
    LONGEST,
    LOOKOUT,
    NIGHT,
    PLAYS,
    ROLES,
    Card,
    Play,
    Team,
)

from core.session import GameSession, serve
from interfaces import TextContent, ToolCall, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

MESSAGE: JsonObject = {
    "type": "string",
    "description": f"At most {LONGEST} characters. It uses up your budget.",
}
PLAY: JsonObject = {
    "type": "object",
    "properties": {
        "card": {"type": "integer", "minimum": 1, "description": "The number of a card in your hand"},
        "foe": {"type": "string", "description": "The name of a foe that still stands"},
    },
    "required": ["card", "foe"],
}
TOOLS = [
    ToolSpec(
        "look",
        "Wait until it is your turn, then see what you know. Free.",
        {"type": "object", "properties": {}},
    ),
    ToolSpec(
        "speak",
        "Only the Lookout, at the start of a round: send the Keeper a message. It may be empty.",
        {"type": "object", "properties": {"message": MESSAGE}, "required": ["message"]},
    ),
    ToolSpec(
        "play",
        f"Play 0 to {PLAYS} cards of your hand, each against a foe. The Keeper can add a message.",
        {
            "type": "object",
            "properties": {"cards": {"type": "array", "items": PLAY, "maxItems": PLAYS}, "message": MESSAGE},
            "required": ["cards"],
        },
    ),
]


def card_words(card: Card) -> str:
    return f"ward {card}" if isinstance(card, int) else f"{card[0]} twig {card[1]}"


class Session(GameSession):
    def __init__(self) -> None:
        self.team = Team()
        self._log: list[JsonObject] = []
        self._gone: set[int] = set()

    def tools(self) -> list[ToolSpec]:
        return TOOLS

    def export(self) -> JsonObject:
        return {"log": self._log}

    def leave(self, player: int) -> None:
        """A walker who has stopped does nothing and says nothing any more. The other can go on."""
        self._gone.add(player)
        self._pass_for_the_gone()

    def call(self, call: ToolCall) -> ToolResult:
        team, player = self.team, call.player
        if player not in (LOOKOUT, KEEPER):
            return self._refuse("there are only two players")
        if call.tool not in {tool.name for tool in TOOLS}:
            return self._refuse(f"there is no tool called {call.tool!r}")
        if team.status != "playing":
            return self._text(self._ending())
        mine = team.turn_of == player
        if call.tool == "look":
            return self._text(self._view(player)) if mine else ToolResult((), wait=True)
        # Not held back until the turn comes: it would then be played without having heard the other.
        if not mine:
            return self._refuse("it is not your turn. Call look, which waits for it")
        if (call.tool == "speak") != (team.stage == "speak"):
            return self._refuse("speak comes first in a round" if team.stage == "speak" else "now you play")
        return self._speak(call.arguments) if call.tool == "speak" else self._play(player, call.arguments)

    @staticmethod
    def _text(text: str) -> ToolResult:
        return ToolResult((TextContent(text),))

    @staticmethod
    def _refuse(why: str) -> ToolResult:
        return ToolResult((TextContent(f"Nothing was done: {why}."),), is_error=True)

    def _speak(self, arguments: JsonObject) -> ToolResult:
        message = arguments.get("message")
        if not isinstance(message, str):
            return self._refuse("`message` must be text. It may be empty")
        if problem := self.team.why_not_say(message):
            return self._refuse(problem)
        self.team.speak(message)
        self._log.append({"message": message})
        return self._done("You have spoken.")

    def _play(self, player: int, arguments: JsonObject) -> ToolResult:
        message = arguments.get("message") or ""
        if not isinstance(message, str):
            return self._refuse("`message` must be text")
        if message and player == LOOKOUT:
            return self._refuse("the Lookout speaks at the start of a round, not now")
        plays = self._read(arguments.get("cards"))
        if isinstance(plays, str):
            return self._refuse(plays)
        if problem := self.team.why_not_play(plays) or self.team.why_not_say(message):
            return self._refuse(problem)
        foes, hand = self.team.foes, self.team.hands[player]
        off = [self.team.hit(hand[card]) for card, _ in plays] if player == LOOKOUT else []
        self.team.play(plays, message)
        self._log.append({"plays": [list(play) for play in plays], "message": message})
        if player == KEEPER:
            return self._done("Your wards stand.")
        hits = [f"{foes[foe].name} for {hit}" for (_, foe), hit in zip(plays, off, strict=True)]
        return self._done(f"You hit {' and '.join(hits)}." if hits else "You hit nobody.")

    def _read(self, cards: object) -> list[Play] | str:
        """The plays, or what is wrong with them."""
        if not isinstance(cards, list):
            return "`cards` must be a list, which may be empty"
        names = [foe.name for foe in self.team.foes]
        plays: list[Play] = []
        for entry in cards:
            if not isinstance(entry, dict) or type(entry.get("card")) is not int:
                return "each card needs its number, `card`, and a `foe`"
            if entry.get("foe") not in names:
                return f"`foe` must be one of {', '.join(names)}"
            plays.append((entry["card"] - 1, names.index(entry["foe"])))
        return plays

    def _done(self, text: str) -> ToolResult:
        self._pass_for_the_gone()
        if self.team.status != "playing":
            return self._text(f"{text}\n{self._ending()}")
        return ToolResult((TextContent(text),), follow_up="look")

    def _pass_for_the_gone(self) -> None:
        while self.team.status == "playing" and self.team.turn_of in self._gone:
            if self.team.stage == "speak":
                self.team.speak("")
                self._log.append({"message": ""})
            else:
                self.team.play([])
                self._log.append({"plays": [], "message": ""})

    def _ending(self) -> str:
        team = self.team
        if team.status == "won":
            return f"All {len(FIGHTS)} fights are won. You are through. The run is over."
        why = "Your bark is gone" if team.bark == 0 else f"{NIGHT} rounds have passed"
        return f"{why}. You won {team.fight} of {len(FIGHTS)} fights. The run is over."

    def _view(self, player: int) -> str:
        """Names every fact that this player may know. The other's hand and secret are not in it."""
        team, other = self.team, 1 - player
        where = f"Fight {team.fight + 1} of {len(FIGHTS)}, round {team.round} of {NIGHT}"
        lines = [f"You are the {ROLES[player]}. {where}. The team has {team.bark} bark."]
        if team.news and (team.stage == "speak" or player == KEEPER):
            lines.append(f"Last round: {'; '.join(team.news).rstrip('.')}.")
        if player == KEEPER:
            lines.append(f"THE SEASON IS {team.season.upper()}. Only you can see it.")
        lines.append("Foes:")
        for place in team.standing():
            foe = team.foes[place]
            blow = f", ABOUT TO STRIKE FOR {foe.blow}. Only you can see it" if player == LOOKOUT else ""
            lines.append(f"  {foe.name}: {foe.bark} bark{blow}")
        hand = [f"{n}. {card_words(card)}" for n, card in enumerate(team.hands[player], 1)]
        lines.append(f"Your hand: {', '.join(hand)}")
        if team.stage != "speak":
            said = team.heard[other]
            lines.append(
                f"The {ROLES[other]} says: {said!r}" if said else f"The {ROLES[other]} says nothing."
            )
        lines.append(f"Characters you have left: {team.left[player]}")
        match team.stage:
            case "speak":
                lines.append("Now call speak.")
            case "keeper":
                lines.append("Now call play with your wards, and a message to the Lookout if you want.")
            case _:
                lines.append(
                    f"Now call play with your twigs. In its own season a twig hits {IN_SEASON} times as hard."
                )
        return "\n".join(lines)


if __name__ == "__main__":
    serve(Session())
