"""A model as the player of a playtest: what it is told, reminded of and allowed to spend.

An eval meets the same loops with a partner of its own, which does none of this.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable, Coroutine, Sequence
from contextlib import suppress
from typing import Any

from playtester.agents.answering import Answering
from playtester.agents.interface import JsonObject, Picture, PlayerError
from playtester.agents.loop import Answer, Image, Partner, Request, Used
from playtester.agents.prices import Price
from playtester.agents.session import FINISH, STOPPED, Session

SYSTEM = "You play a game to test it for its makers. Act only through the tools you are given."
REMIND = f"You have not handed in your review. Go on playing, or call the tool `{FINISH}` now."
MOST_REMINDERS = 2
LAST_WORDS_SEC = 20.0  # for the closing line and the bill, after the review
MOST_OUTPUT = 8000  # tokens in one answer
LEAST_OUTPUT = 400  # with less money than this buys, a turn makes no sense
PICTURE_TOKENS = 1500  # until the server has told us
SILENT = "the model used no tool at all"
ENDS = {
    "money": "the money for this playtest is used up",
    "turns": "too many turns",
    "memory": "the game's texts and pictures no longer fit this model's memory",
}

Loop = Callable[[Request, Partner], Coroutine[Any, Any, None]]


class SessionPartner(Partner):
    """Between a model and the session that it plays in."""

    def __init__(
        self, session: Session, price: Price | None, asked: str = "", allowed: Sequence[str] = ()
    ) -> None:
        self.session, self.price = session, price
        self.answering = Answering(asked, allowed)
        self.reminders = 0
        self.tried = False  # Whether the model has asked for any tool, also in vain.
        # What a conversation has cost so far, for the Agent SDK, which corrects it with sums of its own.
        self.known_cost = 0.0
        self.known_output = 0
        self.known_turns: set[str | None] = set()
        # And for servers that only count tokens: how much the next request will send again.
        self.last_input = 0
        self.per_picture = PICTURE_TOKENS
        self.new = (0, 0)

    async def call(self, tool: str, arguments: JsonObject) -> Answer:
        reply = await asyncio.to_thread(self.session.call, tool, arguments)
        picture = (_image(reply.picture),) if reply.picture is not None else ()
        return Answer((reply.text, *picture), reply.is_error)

    def said(self, text: str) -> None:
        self.session.said(text)

    def thought(self, text: str) -> None:
        self.session.thought(text)

    def answered(self, model: str) -> None:
        if model not in self.answering.by:
            self.session.recorder.write("model", self.session.player, step=self.session.actions, model=model)
        self.answering.heard(model)

    def called(self, tool: str, arguments: JsonObject) -> None:
        self.tried = True

    def stopped(self, why: str) -> None:
        self.session.end(ENDS[why])

    @property
    def over(self) -> bool:
        return self.session.over is not None

    def seconds_left(self) -> float:
        return self.session.seconds_left()

    @property
    def talks_back(self) -> bool:
        return True

    def reminder(self) -> str | None:
        if self.session.review is None and self.reminders < MOST_REMINDERS:
            self.reminders += 1
            return REMIND
        if self.session.review:
            self.session.end("finished")
        else:
            self.session.end("stopped without a review" if self.tried else SILENT)
        return None

    def go_on_blind(self) -> bool:
        if not self.session.pictures:
            return False
        self.session.pictures = False
        self.session.recorder.write("limit", self.session.player, why="this model cannot see pictures.")
        return True

    # Money

    def used_so_far(self, used: Used, turn: str | None) -> None:
        # One turn can arrive as several messages, each with the usage of the whole turn.
        if turn is not None and turn in self.known_turns:
            return
        self.known_turns.add(turn)
        cost = None
        if (price := self.price) is not None:
            new = used.input - used.cached - used.kept
            cost = new * price.input + used.cached * price.cached + used.kept * price.written
            cost = (cost + used.output * price.output) / 1e6
            self.known_cost += cost
        self.session.spend(turns=1, input_tokens=used.input, output_tokens=used.output, cost=cost)

    def settled(self, turns: int, used: Used, cost: float | None) -> None:
        # The parts of a turn arrive before it is written to its end, so only this count is whole.
        self.known_output += used.output
        self.session.spend(output_tokens=self.known_output - self.session.spent.output_tokens)
        if cost is not None:
            self.session.spend(cost=cost - self.known_cost)
            self.known_cost = cost

    def most_output(self, characters: int, pictures: int) -> int:
        """Sees to it that no request is sent that could cost more than what is left."""
        self.new = characters, pictures
        limit = self.session.limits.cost
        if limit is None or self.price is None or self.price.free:
            return MOST_OUTPUT
        going_in = self.last_input + characters / 3 + pictures * self.per_picture
        left = limit - (self.session.spent.cost or 0.0) - going_in * self.price.input / 1e6
        most = int(left * 1e6 / self.price.output) if self.price.output else MOST_OUTPUT
        return min(MOST_OUTPUT, most) if most >= LEAST_OUTPUT else 0

    def used(self, used: Used) -> None:
        characters, pictures = self.new
        # Some servers do not say what a request used. Then a careful guess counts.
        put_in = used.input or int(self.last_input + characters / 3 + pictures * self.per_picture)
        out = used.output or int(used.written / 3)
        if pictures and used.input:
            grown = (put_in - self.last_input - characters / 4) / pictures
            self.per_picture = max(self.per_picture, int(grown))
        self.last_input = put_in + out
        cost = None
        if self.price is not None:
            cost = (put_in * self.price.input + out * self.price.output) / 1e6
        self.session.spend(turns=1, input_tokens=put_in, output_tokens=out, cost=cost)


def _image(picture: Picture) -> Image:
    return Image(base64.b64encode(picture.data).decode(), picture.media_type)


def play_with(
    loop: Loop,
    session: Session,
    model: str,
    effort: str,
    price: Price | None,
    allowed: Sequence[str] = (),
    *,
    shown: bool = True,
) -> None:
    """Has a model play a session to its end. Runs in the player's own thread.

    `shown`: the first picture of the game comes with the first message, and not only later.

    Raises PlayerError if the model only ever wrote text: that is no playtest, however well it ended.
    """
    picture = session.last.picture if session.pictures and shown else None
    request = Request(
        model, SYSTEM, session.prompt, session.tools, effort, (_image(picture),) if picture else (),
        max_turns=session.limits.actions * 2 + 20, max_cost=session.limits.cost,
        name="game", folder="playtester-", client="playtester",
        thoughts=session.taste,
    )  # fmt: skip
    partner = SessionPartner(session, price, model, allowed)
    asyncio.run(_until_over(loop(request, partner), session))
    if session.over == SILENT:
        raise PlayerError(
            f"{SILENT}, so it did not play. Its server may not support tool calls",
            "choose a model that supports them, and switch them on in your server if it has a setting for it",
        )
    if session.spent.turns:
        partner.answering.check_known()


async def _until_over(talk: Coroutine[Any, Any, None], session: Session) -> None:
    """Ends the talk when the time is up, also in the middle of an answer."""
    task = asyncio.create_task(talk)
    over_since: float | None = None
    clock = asyncio.get_running_loop().time
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=0.5)
            if session.seconds_left() <= 0:
                session.end("out of time")
                break
            if session.stopping.is_set():
                session.end(STOPPED)
                break  # Nobody waits for the last words, and what was used so far still gets into the report.
            if session.over:
                over_since = over_since or clock()
                if clock() - over_since > LAST_WORDS_SEC:
                    break
        if task.done():
            task.result()
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await task
    session.end("stopped without a review")
