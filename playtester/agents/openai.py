"""Any model behind a server that speaks OpenAI's Chat Completions API, also one on your own machine.

The server is `OPENAI_BASE_URL` (OpenAI's own if it is not set) and the key is `OPENAI_API_KEY`, which local
servers often do not need. Neither is ever written into a record. This needs nothing but Python.
"""

from __future__ import annotations

import asyncio
import difflib
import http.client
import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from email.message import Message
from functools import partial
from typing import IO, Any, TypeVar
from urllib.parse import urlsplit

from playtester.agents.interface import JsonObject, PlayerError, Tool, UsageError
from playtester.agents.loop import Answer, Image, Partner, Request, Used
from playtester.agents.player import play_with
from playtester.agents.prices import FREE, Price
from playtester.agents.session import Session

OFFICIAL = "https://api.openai.com/v1"
LOCAL = ("127.0.0.1", "localhost", "::1")
REQUEST_SEC = 1800.0  # for one answer. Models on a small machine can take long
RETRIES = 5
RETRY_SEC = 2.0
MAX_RETRY_SEC = 60.0
RETRY_CODES = (408, 409, 429, 500, 502, 503, 504, 529)
NO_TOOLS = re.compile(r"(?:not|n't) support (?:\w+ )?(?:tools?|functions?)\b", re.IGNORECASE)
NO_PICTURES = re.compile(r"image|vision|multi-?modal|content.*(?:string|text)", re.IGNORECASE)
# vLLM says this until it is started with two more options.
TOOLS_OFF = re.compile(r"tool.choice|tool-call-parser", re.IGNORECASE)
FULL = re.compile(r"context[ _](?:length|window|size)|maximum context|too many tokens", re.IGNORECASE)


T = TypeVar("T")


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
                "OpenAI's server needs a key in OPENAI_API_KEY",
                "set it, or OPENAI_BASE_URL for a server of your own",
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

    def request(
        self,
        path: str,
        body: JsonObject | None = None,
        timeout: float = REQUEST_SEC,
        client: str = "playtester",
    ) -> JsonObject:
        headers = {"Content-Type": "application/json", "User-Agent": client}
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
        flags = "--enable-auto-tool-choice and --tool-call-parser"
        return f"start the server with tool calls switched on. For vLLM: {flags}"
    try:
        names = [str(entry["id"]) for entry in server.request("/models", None, 20)["data"]]
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return "is OPENAI_BASE_URL right? It usually ends in /v1"
    if not names or model in names:
        return ""
    near = [n for n in names if model in n][:5] or difflib.get_close_matches(model, names, n=3)
    meant = f"Did you mean {' or '.join(near)}?" if near else f"It has: {', '.join(names[:10])}"
    return f"the server has no model {model!r}. {meant}"


def _pause(attempt: int, retry_after: str | None) -> float:
    try:
        wait = float(retry_after or "")
    except ValueError:
        wait = RETRY_SEC * 2**attempt
    return min(max(wait, 0.0), MAX_RETRY_SEC)


async def in_thread(work: Callable[[], T]) -> T:
    """Like `asyncio.to_thread`, but giving up does not have to wait for the work to end."""
    loop = asyncio.get_running_loop()
    done: asyncio.Future[T] = loop.create_future()

    def settle(result: T | None, error: BaseException | None) -> None:
        if done.done():
            return
        if error is None:
            done.set_result(result)  # type: ignore[arg-type]  # None only if T allows it
        else:
            done.set_exception(error)

    def run() -> None:
        result: T | None = None
        failure: BaseException | None = None
        try:
            result = work()
        except Exception as error:  # noqa: BLE001 - handed to whoever awaits it
            failure = error
        if not loop.is_closed():
            loop.call_soon_threadsafe(settle, result, failure)

    threading.Thread(target=run, daemon=True).start()
    return await done


async def complete(server: Server, body: JsonObject, partner: Partner, client: str) -> JsonObject:
    """One answer from the model. A busy server gets a few more tries, as long as there is time."""
    problem = "there was no time left to ask"
    for attempt in range(RETRIES + 1):
        retry_after: str | None = None
        left = partner.seconds_left()
        limit = REQUEST_SEC if left is None else max(5.0, left)
        try:
            ask = partial(server.request, "/chat/completions", body, limit, client)
            return await in_thread(ask)
        except urllib.error.HTTPError as error:
            message, code = _explain(error.read())
            problem = f"the model's server answered {error.code}: {message}"
            if error.code in (400, 413) and (code == "context_length_exceeded" or FULL.search(message)):
                raise ContextFull from error
            if error.code in (400, 404, 415, 422) and NO_PICTURES.search(message) and partner.go_on_blind():
                raise PicturesRefused from error
            if error.code not in RETRY_CODES or code == "insufficient_quota":
                hint = ""
                if error.code in (400, 404):
                    hint = await in_thread(partial(_hint, server, message, str(body["model"])))
                elif error.code in (401, 403):
                    hint = "is OPENAI_API_KEY right for this server?"
                raise PlayerError(server.hide_key(problem), hint) from None
            retry_after = error.headers.get("Retry-After")
        except (OSError, http.client.HTTPException) as error:
            problem = f"the model's server cannot be reached: {error}"
        except ValueError as error:
            raise PlayerError(f"the model's server sent something that is not an answer: {error}") from error
        wait, left = _pause(attempt, retry_after), partner.seconds_left()
        if attempt == RETRIES or partner.over or (left is not None and wait > left):
            break
        await asyncio.sleep(wait)
    raise PlayerError(server.hide_key(problem), "is the server running?" if server.local else "")


def _function(tool: Tool) -> JsonObject:
    return {
        "type": "function",
        "function": {"name": tool.name, "description": tool.description, "parameters": tool.schema},
    }


async def _answer(partner: Partner, call: JsonObject) -> Answer:
    """Carry out one call. Anything malformed goes back to the model as an error that it can correct."""
    function = call.get("function") or {}
    name, raw = str(function.get("name", "")), function.get("arguments")
    try:
        arguments = json.loads(raw) if isinstance(raw, str) and raw.strip() else raw or {}
    except (ValueError, RecursionError):
        partner.called(name, {})
        return partner.malformed(name, "the arguments are not valid JSON")
    if not isinstance(arguments, dict):
        partner.called(name, {})
        return partner.malformed(name, "the arguments must be a JSON object")
    partner.called(name, arguments)
    return await partner.call(name, arguments)


def _tool_messages(answers: list[tuple[str, Answer]]) -> list[JsonObject]:
    """Tool messages can only hold text, so pictures follow in one message from the user."""
    messages: list[JsonObject] = []
    pictures: list[JsonObject] = []
    for call_id, answer in answers:
        lines = [part for part in answer.content if isinstance(part, str)]
        for image in (part for part in answer.content if isinstance(part, Image)):
            pictures.append(_picture(image))
            lines.append(f"[picture {len(pictures)} is in the next message]")
        text = ("Error: " if answer.is_error else "") + "\n".join(lines)
        messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
    if pictures:
        note = {"type": "text", "text": f"The {len(pictures)} picture(s) from your tool calls, in order:"}
        messages.append({"role": "user", "content": [note, *pictures]})
    return messages


def _picture(image: Image) -> JsonObject:
    return {"type": "image_url", "image_url": {"url": f"data:{image.media_type};base64,{image.base64}"}}


def _without_pictures(messages: list[JsonObject]) -> None:
    for message in messages:
        if isinstance(message.get("content"), list):
            message["content"] = "\n".join(p["text"] for p in message["content"] if p["type"] == "text")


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


def _message(reply: JsonObject, server: Server) -> dict[str, Any]:
    try:
        return dict(reply["choices"][0]["message"])
    except (KeyError, IndexError, TypeError, ValueError):
        why = server.hide_key(str(reply.get("error", "a reply without a message")))[:500]
        raise PlayerError(f"the model's server sent no answer: {why}") from None


async def converse(request: Request, partner: Partner) -> None:
    """Returns when the model stops, or is stopped. Raises PlayerError if it could not be asked."""
    server = Server.from_environment()
    prompt: str | list[JsonObject] = request.prompt
    if request.picture is not None:
        prompt = [{"type": "text", "text": request.prompt}, _picture(request.picture)]
    messages: list[JsonObject] = [
        {"role": "system", "content": request.system},
        {"role": "user", "content": prompt},
    ]
    tools = [_function(t) for t in request.tools]
    body: JsonObject = {"model": request.model, "messages": messages, "tools": tools}
    if request.effort:
        body["reasoning_effort"] = request.effort
    limit_name = "max_completion_tokens" if server.official else "max_tokens"
    turns = sent = 0
    while not partner.over:
        if turns == request.max_turns:
            partner.stopped("turns")
            return
        characters, pictures = _size(messages[sent:])
        most = partner.most_output(characters + (0 if sent else len(json.dumps(tools))), pictures)
        if most == 0:
            partner.stopped("money")
            return
        if most is not None:
            body[limit_name] = most
        try:
            reply = await complete(server, body, partner, request.client)
        except PicturesRefused:
            _without_pictures(messages)
            continue
        except ContextFull:
            if not turns:
                raise PlayerError("the prompt alone does not fit this model's context") from None
            partner.stopped("memory")
            return
        message = _message(reply, server)
        turns += 1
        text, calls = message.get("content"), list(message.get("tool_calls") or ())
        usage = reply.get("usage") or {}
        put_in, out = int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
        partner.used(Used(put_in, out, written=len(f"{text or ''}{json.dumps(calls)}")))
        if isinstance(name := reply.get("model"), str) and name:
            partner.answered(name)
        # OpenAI itself keeps this back. Others send it, under one of two names.
        thought = message.get("reasoning_content") or message.get("reasoning")
        if isinstance(thought, str):
            partner.thought(thought)
        if isinstance(text, str) and text.strip():
            partner.said(text)
        for number, call in enumerate(calls):
            # Some servers leave the id out, but the answer has to name one.
            call["id"] = str(call.get("id") or f"call_{turns}_{number}")
        spoken: JsonObject = {"role": "assistant", "content": text}
        if calls:
            spoken["tool_calls"] = calls
        messages.append(spoken)
        sent = len(messages)
        if calls:
            messages += _tool_messages([(c["id"], await _answer(partner, c)) for c in calls])
        elif (reminder := partner.reminder()) is not None:
            spoken["content"] = text or ""  # Nothing at all is no message that a server has to take.
            messages.append({"role": "user", "content": reminder})
        else:
            return


@dataclass(slots=True)
class OpenAIPlayer:
    """Plays a playtest."""

    model: str
    effort: str = ""
    price: Price | None = None
    kind: str = "model"
    allowed: Sequence[str] = ()  # the models whose answers count. Empty: all

    def __post_init__(self) -> None:
        self.price = self.price or (FREE if Server.from_environment().local else None)

    @property
    def name(self) -> str:
        return f"openai:{self.model}"

    def play(self, session: Session) -> None:
        play_with(converse, session, self.model, self.effort, self.price or FREE, self.allowed)
