"""Any model behind a server that speaks OpenAI's Chat Completions API, also one on your own machine.

The server is `OPENAI_BASE_URL` (OpenAI's own if it is not set) and the key is `OPENAI_API_KEY`, which local
servers often do not need. Neither is ever written into a record. This needs nothing but Python.
"""

from __future__ import annotations

import base64
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.message import Message
from typing import IO, Any
from urllib.parse import urlsplit

from playtester.agents.interface import JsonObject, PlayerError, Reply, Tool, UsageError
from playtester.agents.prices import FREE, Price
from playtester.agents.session import FINISH, Session

OFFICIAL = "https://api.openai.com/v1"
LOCAL = ("127.0.0.1", "localhost", "::1")
SYSTEM = "You play a game to test it for its makers. Act only through the tools you are given."
REMIND = f"You have not handed in your review. Go on playing, or call the tool `{FINISH}` now."
MOST_REMINDERS = 2
RETRIES = 5
MAX_RETRY_SEC = 60.0
RETRY_CODES = (408, 409, 429, 500, 502, 503, 504, 529)
MOST_OUTPUT = 8000  # tokens in one answer
LEAST_OUTPUT = 400  # with less money than this buys, a turn makes no sense
PICTURE_TOKENS = 1500  # until the server has told us
NO_TOOLS = re.compile(r"(?:not|n't) support (?:\w+ )?(?:tools?|functions?)\b", re.IGNORECASE)
NO_PICTURES = re.compile(r"image|vision|multi-?modal|content.*(?:string|text)", re.IGNORECASE)
# vLLM says this until it is started with two more options.
TOOLS_OFF = re.compile(r"tool.choice|tool-call-parser", re.IGNORECASE)
FULL = re.compile(r"context[ _](?:length|window|size)|maximum context|too many tokens", re.IGNORECASE)


class ContextFull(Exception):
    pass


class PicturesRefused(Exception):
    pass


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Following one would hand the key to another server."""

    def redirect_request(
        self, req: urllib.request.Request, fp: IO[bytes], code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None


@dataclass(frozen=True, slots=True)
class Server:
    url: str
    key: str = field(repr=False)

    @classmethod
    def from_environment(cls) -> Server:
        url = (os.environ.get("OPENAI_BASE_URL", "").strip() or OFFICIAL).rstrip("/")
        server = cls(url, os.environ.get("OPENAI_API_KEY", "").strip())
        if urlsplit(url).scheme not in ("http", "https"):
            raise UsageError("OPENAI_BASE_URL must start with http:// or https://", "it usually ends in /v1")
        if server.official and not server.key:
            raise UsageError(
                "OpenAI's server needs a key",
                "set OPENAI_API_KEY, or OPENAI_BASE_URL for a server of your own",
            )
        return server

    @property
    def official(self) -> bool:
        return urlsplit(self.url).hostname == urlsplit(OFFICIAL).hostname

    @property
    def local(self) -> bool:
        return urlsplit(self.url).hostname in LOCAL

    def hide_key(self, text: str) -> str:
        return text.replace(self.key, "[key]") if self.key else text

    def request(self, path: str, body: JsonObject | None, timeout: float) -> JsonObject:
        headers = {"Content-Type": "application/json", "User-Agent": "playtester"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        data = None if body is None else json.dumps(body).encode()
        handlers: list[urllib.request.BaseHandler] = [_NoRedirects()]
        if self.local:
            handlers.append(urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(*handlers)
        with opener.open(urllib.request.Request(self.url + path, data, headers), timeout=timeout) as reply:
            answer = json.loads(reply.read())
        if not isinstance(answer, dict):
            raise ValueError("the reply is not a JSON object")
        return answer


def _explain(body: bytes) -> tuple[str, str]:
    """The message and the code in an error reply, however the server words it."""
    text = body.decode(errors="replace")
    try:
        error = json.loads(text)["error"]
        if isinstance(error, dict):
            return str(error.get("message", error)), str(error.get("code", ""))
        return str(error), ""
    except (ValueError, KeyError, TypeError):
        return text[:500], ""


def _hint(server: Server, message: str, model: str) -> str:
    """What to do about the refusals that beginners meet most."""
    if NO_TOOLS.search(message):
        return "a player needs a model that supports tool calls: choose another one"
    if TOOLS_OFF.search(message):
        return (
            "start the server with tool calls on. For vLLM: --enable-auto-tool-choice and --tool-call-parser"
        )
    try:
        names = [str(entry["id"]) for entry in server.request("/models", None, 20)["data"]]
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return "is OPENAI_BASE_URL right? It usually ends in /v1"
    if not names or model in names:
        return ""
    return f"the server has no model {model!r}. It has: {', '.join(names[:10])}"


def _pause(attempt: int, retry_after: str | None) -> float:
    try:
        wait = float(retry_after or "")
    except ValueError:
        wait = 2.0 * 2**attempt
    return min(max(wait, 0.0), MAX_RETRY_SEC)


def complete(server: Server, body: JsonObject, session: Session) -> JsonObject:
    """One answer from the model. A busy server gets a few more tries, as long as there is time."""
    problem = "there was no time left to ask"
    for attempt in range(RETRIES + 1):
        retry_after: str | None = None
        try:
            return server.request("/chat/completions", body, max(5.0, session.seconds_left()))
        except urllib.error.HTTPError as error:
            message, code = _explain(error.read())
            problem = f"the model's server answered {error.code}: {message}"
            if error.code in (400, 413) and (code == "context_length_exceeded" or FULL.search(message)):
                raise ContextFull from error
            if error.code in (400, 404, 415, 422) and session.pictures and NO_PICTURES.search(message):
                raise PicturesRefused from error
            if error.code not in RETRY_CODES or code == "insufficient_quota":
                hint = _hint(server, message, str(body["model"])) if error.code in (400, 404) else ""
                if error.code in (401, 403):
                    hint = "is OPENAI_API_KEY right for this server?"
                raise PlayerError(server.hide_key(problem), hint) from None
            retry_after = error.headers.get("Retry-After")
        except (OSError, http.client.HTTPException) as error:
            problem = f"the model's server cannot be reached: {error}"
        except ValueError as error:
            raise PlayerError(f"the model's server sent something that is not an answer: {error}") from error
        wait = _pause(attempt, retry_after)
        if attempt == RETRIES or session.over or wait > session.seconds_left():
            break
        time.sleep(wait)
    raise PlayerError(server.hide_key(problem), "is the server running?" if server.local else "")


def _function(tool: Tool) -> JsonObject:
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description, "parameters": tool.schema},
    }


def _answer(session: Session, call: JsonObject) -> Reply:
    """Carry out one call. Anything malformed goes back to the model as an error that it can correct."""
    function = call.get("function") or {}
    raw = function.get("arguments")
    try:
        arguments = json.loads(raw) if isinstance(raw, str) and raw.strip() else raw or {}
    except (ValueError, RecursionError):
        return Reply("Nothing was done: the arguments are not valid JSON.", is_error=True)
    return session.call(str(function.get("name", "")), arguments)


def _tool_messages(answers: list[tuple[str, Reply]]) -> list[JsonObject]:
    """Tool messages can only hold text, so pictures follow in one message from the user."""
    messages: list[JsonObject] = []
    pictures: list[JsonObject] = []
    for call_id, reply in answers:
        text = ("Error: " if reply.is_error else "") + reply.text
        if reply.picture is not None:
            pictures.append(_picture(reply))
            text += f"\n[picture {len(pictures)} is in the next message]"
        messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
    if pictures:
        note = {"type": "text", "text": f"The {len(pictures)} picture(s) from your tool calls, in order:"}
        messages.append({"role": "user", "content": [note, *pictures]})
    return messages


def _picture(reply: Reply) -> JsonObject:
    assert reply.picture is not None
    data = base64.b64encode(reply.picture.data).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{reply.picture.media_type};base64,{data}"}}


def _without_pictures(messages: list[JsonObject]) -> None:
    for message in messages:
        if isinstance(message.get("content"), list):
            message["content"] = "\n".join(p["text"] for p in message["content"] if p["type"] == "text")


@dataclass(slots=True)
class Purse:
    """Sees to it that no request is sent that could cost more than what is left."""

    session: Session
    price: Price
    last_input: int = 0
    per_picture: int = PICTURE_TOKENS

    def most_output(self, new_characters: int, new_pictures: int) -> int:
        """How long the next answer may be. 0 if the next request does not fit any more."""
        limit = self.session.limits.cost
        if limit is None or self.price.free:
            return MOST_OUTPUT
        going_in = self.last_input + new_characters / 3 + new_pictures * self.per_picture
        left = limit - (self.session.spent.cost or 0.0) - going_in * self.price.input / 1e6
        most = int(left * 1e6 / self.price.output) if self.price.output else MOST_OUTPUT
        return min(MOST_OUTPUT, most) if most >= LEAST_OUTPUT else 0

    def pay(self, usage: JsonObject, characters: int, pictures: int, answer: str) -> None:
        # Some servers do not say what a request used. Then a careful guess counts.
        guess = int(self.last_input + characters / 3 + pictures * self.per_picture)
        put_in = int(usage.get("prompt_tokens") or guess)
        out = int(usage.get("completion_tokens") or len(answer) / 3)
        if pictures and usage.get("prompt_tokens"):
            grown = (put_in - self.last_input - characters / 4) / pictures
            self.per_picture = max(self.per_picture, int(grown))
        self.last_input = put_in + out
        cost = (put_in * self.price.input + out * self.price.output) / 1e6
        self.session.spend(turns=1, input_tokens=put_in, output_tokens=out, cost=cost)


def _size(messages: list[JsonObject]) -> tuple[int, int]:
    """Characters and pictures."""
    characters = pictures = 0
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            pictures += sum(p["type"] == "image_url" for p in content)
            characters += sum(len(p.get("text", "")) for p in content)
        else:
            characters += len(content or "")
    return characters, pictures


@dataclass(slots=True)
class OpenAIPlayer:
    model: str
    effort: str = ""
    price: Price | None = None
    kind: str = "model"

    def __post_init__(self) -> None:
        self.price = self.price or (FREE if Server.from_environment().local else None)

    @property
    def name(self) -> str:
        return f"openai:{self.model}"

    def play(self, session: Session) -> None:
        server = Server.from_environment()
        purse = Purse(session, self.price or FREE)
        messages: list[JsonObject] = [{"role": "system", "content": SYSTEM}]
        first: list[JsonObject] = [{"type": "text", "text": session.prompt}]
        if session.last.picture is not None and session.pictures:
            first.append(_picture(session.last))
        messages.append({"role": "user", "content": first if len(first) > 1 else session.prompt})
        tools = [_function(t) for t in session.tools]
        body: JsonObject = {"model": self.model, "messages": messages, "tools": tools}
        if self.effort:
            body["reasoning_effort"] = self.effort
        limit_name = "max_completion_tokens" if server.official else "max_tokens"
        sent, reminders = 0, 0
        while not session.over:
            characters, pictures = _size(messages[sent:])
            characters += 0 if sent else len(json.dumps(tools))
            most = purse.most_output(characters, pictures)
            if not most:
                session.end("the money for this playtest is used up")
                return
            body[limit_name] = most
            try:
                reply = complete(server, body, session)
            except PicturesRefused:
                session.pictures = False
                _without_pictures(messages)
                session.recorder.write("limit", session.player, why="this model cannot see pictures.")
                continue
            except ContextFull:
                session.end("the game's texts and pictures no longer fit this model's memory")
                return
            message = self._message(reply, server)
            text, calls = message.get("content"), list(message.get("tool_calls") or ())
            purse.pay(reply.get("usage") or {}, characters, pictures, f"{text or ''}{json.dumps(calls)}")
            if isinstance(text, str):
                session.said(text)
            for number, call in enumerate(calls):
                # Some servers leave the id out, but the answer has to name one.
                call["id"] = str(call.get("id") or f"call_{session.spent.turns}_{number}")
            spoken: JsonObject = {"role": "assistant", "content": text or ""}
            if calls:
                spoken["tool_calls"] = calls
            messages.append(spoken)
            sent = len(messages)
            if calls:
                messages += _tool_messages([(c["id"], _answer(session, c)) for c in calls])
            elif session.review is not None:
                session.end("finished")  # It did not answer the closing question.
            elif reminders < MOST_REMINDERS:
                reminders += 1
                messages.append({"role": "user", "content": REMIND})
            else:
                session.end("stopped without a review")

    @staticmethod
    def _message(reply: JsonObject, server: Server) -> dict[str, Any]:
        try:
            return dict(reply["choices"][0]["message"])
        except (KeyError, IndexError, TypeError, ValueError):
            why = server.hide_key(str(reply.get("error", "a reply without a message")))[:500]
            raise PlayerError(f"the model's server sent no answer: {why}") from None
