"""Taste mode: the player still goes for the goal of the game, and reflects on the way.

Which questions come when is decided here. They take turns, so that no two pauses in a row ask the same, and
those that nobody has spoken to yet come first. The words never suggest that something was good.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from playtester.agents.interface import JsonObject, Tool
from playtester.taste.criteria import CRITERIA, NAMES, criterion

REFLECT = "reflect"
REFLECT_EVERY = 8  # actions
AT_ONCE = 2  # questions in one pause
AT_THE_END = 3
END = "end"

REFLECT_TOOL = Tool(
    REFLECT,
    "Say how the game is to play, in your own words: a moment that you mean, what you did, what came of it "
    "and what you made of it. It costs no action and no game time. Call it when the tester asks, and by "
    "yourself when something strikes you, good or bad. A complaint is as useful as praise.",
    {
        "type": "object",
        "properties": {
            "thoughts": {
                "type": "string",
                "description": "Your own words first, as to a friend who makes games. Name the moment",
            },
            "criteria": {
                "type": "array",
                "items": {"type": "string", "enum": list(NAMES)},
                "description": "Then which of these your words spoke to. Leave out the others: "
                + ", ".join(f"{each.name} ({each.title.lower()})" for each in CRITERIA),
            },
        },
        "required": ["thoughts", "criteria"],
    },
)

LEADS = {
    "asked": "A pause to reflect.",
    "won": "You have just won. Reflect before you go on.",
    "lost": "You have just lost. Reflect before you go on.",
    "ended": "The game has just ended. Reflect before you go on.",
    "crash": "The game has just crashed. Reflect before you go on.",
    "hang": "The game has just stopped answering. Reflect before you go on.",
    END: "Your review is in. One last reflection, on the whole session.",
}
# What an event is most likely to say something about. The second question is whoever's turn it is.
FITTING = {
    "won": "challenge",
    "lost": "challenge",
    "ended": "replay",
    "crash": "feedback",
    "hang": "feedback",
}


def told(every: int) -> str:
    """For the prompt, in place of what it says about notes."""
    return (
        "- Go for the goal, as a player would. On the way, notice the taste of the game: what it is like to "
        "play from one moment to the next, for better and for worse.\n"
        "- Think out loud. Beside each action, write a sentence or two: what you see, what you expect to "
        "happen, and what you make of it. Say it when you are bored, lost or annoyed too.\n"
        f"- About every {every} actions, and when something ends or breaks, a tester asks you to reflect. "
        f"Answer with `{REFLECT}`, once each time, about moments that you can name. Do not repeat what you "
        "said before, and do not look for something nice to say.\n"
        "- A bug, or something that blocks you, also goes into `write_note`, at that moment.\n"
    )


@dataclass(slots=True)
class Reflections:
    """What one player was asked, and what it has spoken to."""

    every: int = REFLECT_EVERY
    why: str = ""  # the reason for the question that is open, or nothing
    asked: tuple[str, ...] = ()
    asked_at: int = 0
    spoken: set[str] = field(default_factory=set)
    _turns: Counter[str] = field(default_factory=Counter)

    def is_time(self, actions: int) -> bool:
        return actions - self.asked_at >= self.every

    def ask(self, why: str, actions: int) -> None:
        by_turn = sorted(NAMES, key=lambda name: (name in self.spoken, self._turns[name], NAMES.index(name)))
        if why == END:
            silent = [name for name in by_turn if name not in self.spoken and name != "replay"]
            chosen = silent[: AT_THE_END - 1]
            if not chosen or "replay" not in self.asked:  # Not twice in a row, unless nothing else is left.
                chosen.append("replay")
        else:
            first = [FITTING[why]] if why in FITTING else []
            others = [name for name in by_turn if name not in first and name not in self.asked]
            chosen = [*first, *others][:AT_ONCE]
        self.why, self.asked, self.asked_at = why, tuple(chosen), actions
        self._turns.update(chosen)

    @property
    def question(self) -> str:
        lines = "\n".join(f"- {name}: {criterion(name).question}" for name in self.asked)
        return (
            f"[tester] {LEADS[self.why]} Call `{REFLECT}`. Something to think about:\n{lines}\n"
            "Say what happened, not only how good it was. If you have nothing to say about one, say that."
        )

    def answered(self, arguments: JsonObject, actions: int) -> JsonObject:
        """The line for the transcript, without its kind, player and step."""
        given: list[Any] = arguments["criteria"]
        names = [name for name in dict.fromkeys(map(str, given)) if name in NAMES]
        line: JsonObject = {
            "why": self.why or "own",
            "asked": list(self.asked) if self.why else [],
            "criteria": names,
            "text": str(arguments["thoughts"]).strip(),
        }
        self.spoken.update(names)
        self._turns.update(name for name in names if name not in line["asked"])
        self.why, self.asked_at = "", actions
        return line
