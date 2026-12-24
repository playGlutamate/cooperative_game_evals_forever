"""What it takes to have a model do something with tools: a request, and a partner who answers its calls.

There is one loop for Claude, in claude.py, and one for servers that speak OpenAI's API, in openai.py. A
playtest and an eval are both partners. What only one of them wants, such as a reminder or a limit on money,
is a method that it overrides. The methods here do nothing, so whoever adds nothing sends nothing extra.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from playtester.agents.interface import JsonObject, Tool


@dataclass(frozen=True, slots=True)
class Image:
    """In base64, since that is how it travels: nobody decodes it on the way."""

    base64: str
    media_type: str = "image/png"


@dataclass(frozen=True, slots=True)
class Answer:
    """To one call of a tool, as the model gets it."""

    content: tuple[str | Image, ...]
    is_error: bool = False


@dataclass(frozen=True, slots=True)
class Used:
    """Tokens of one answer. All 0 if the server did not say."""

    input: int = 0
    output: int = 0
    cached: int = 0  # a part of `input`
    kept: int = 0  # a part of `input` too: written into the cache
    written: int = 0  # characters of the answer, for a guess where a server counts no tokens


@dataclass(frozen=True, slots=True)
class Request:
    model: str
    system: str
    prompt: str
    tools: Sequence[Tool]
    effort: str = ""
    picture: Image | None = None  # beside the prompt. Only the loop for OpenAI's API can send it
    max_turns: int | None = None
    max_cost: float | None = None  # dollars. Only the Agent SDK keeps it by itself
    name: str = "task"  # what Claude knows the tools' server as
    folder: str = "cge-agent-"  # the empty one that Claude is started in begins like this
    client: str = "cooperative-game-evals"  # what we call ourselves to an OpenAI-compatible server
    thoughts: bool = False  # ask for a summary of what the model thinks. Only Claude's loop can


class Partner:
    """Whoever wants something of a model. One call at a time, unless the model asks for several at once."""

    async def call(self, tool: str, arguments: JsonObject) -> Answer:
        """Carry out a call. An exception is for a fault of ours, never for one of the model's."""
        raise NotImplementedError

    def malformed(self, tool: str, problem: str) -> Answer:
        """A call whose arguments could not even be read."""
        return Answer((f"Nothing was done: {problem}.",), is_error=True)

    def said(self, text: str) -> None:
        """The model wrote this beside its calls."""

    def thought(self, text: str) -> None:
        """The model thought this before it went on, as far as its server tells."""

    def called(self, tool: str, arguments: JsonObject) -> None:
        """The model asked for this. `call` or `malformed` comes next."""

    def answered(self, model: str) -> None:
        """The server says that this model gave the answer. It comes after the usage, before the next turn."""

    def used(self, used: Used) -> None:
        """The model has given one whole answer. From the loop for OpenAI's API."""

    def used_so_far(self, used: Used, turn: str | None) -> None:
        """What is known during a turn. Its parts come with the same `turn`. From the loop for Claude."""

    def settled(self, turns: int, used: Used, cost: float | None) -> None:
        """The Agent SDK's own sums when the model has stopped. `cost` is that of the whole conversation."""

    def stopped(self, why: str) -> None:
        """The loop ends here, for this reason: `turns`, `money` or `memory`."""

    # What only some partners want

    @property
    def over(self) -> bool:
        """True if the model need not be asked again."""
        return False

    def seconds_left(self) -> float | None:
        return None

    @property
    def talks_back(self) -> bool:
        """Whether `reminder` can ever return something."""
        return False

    def reminder(self) -> str | None:
        """What to say when the model has stopped. None: it may stop."""
        return None

    def most_output(self, characters: int, pictures: int) -> int | None:
        """The most tokens for the next answer, after so much that is new to the model.

        None sends no limit. 0 means that there is no money left for another answer.
        """
        return None

    def go_on_blind(self) -> bool:
        """The model cannot see pictures. True: go on with the texts alone."""
        return False
