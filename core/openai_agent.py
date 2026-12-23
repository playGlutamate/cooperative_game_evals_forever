"""Runs any model behind an OpenAI-compatible Chat Completions server, with only the task's tools.

The server is `OPENAI_BASE_URL` (default: OpenAI's own) and the key is `OPENAI_API_KEY`, which local servers
often do not need. Both stay on the host: containers never see them, and neither is written to a record. The
model gets no tool that is not the task's, because every request lists exactly those and any other name is
refused here.
"""

from __future__ import annotations

import asyncio
import http.client
import json
import os
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from email.message import Message
from typing import IO
from urllib.parse import urlsplit

from core.errors import InfraError, suggest
from core.harness import SYSTEM_PROMPT, AgentRun, Handler, call_tool, note_result, refusal
from core.models import OPENAI_URL, openai_url
from interfaces import ImageContent, TextContent, ToolResult, ToolSpec
from interfaces.serialization import JsonObject

REQUEST_SEC = 1800
RETRIES = 5
RETRY_SEC = 2.0
MAX_RETRY_SEC = 60.0
RETRY_CODES = (408, 409, 429, 500, 502, 503, 504, 529)
LOCAL = ("127.0.0.1", "localhost", "::1")
NO_TOOLS = re.compile(r"(?:not|n't) support (?:\w+ )?(?:tools?|functions?)\b", re.IGNORECASE)
# vLLM says this until it is started with two more options.
TOOLS_OFF = re.compile(r"tool.choice|tool-call-parser", re.IGNORECASE)
MODELS_SHOWN = 10
FULL = re.compile(r"context[ _](?:length|window|size)|maximum context|too many tokens", re.IGNORECASE)


class ContextFullError(Exception):
    """The conversation no longer fits the model. That ends the attempt, and is not the harness's fault."""


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """Following one would hand the key to another server."""

    def redirect_request(
        self, req: urllib.request.Request, fp: IO[bytes], code: int, msg: str, headers: Message, newurl: str
    ) -> None:
        return None


@dataclass(frozen=True, slots=True)
class Server:
    url: str
    key: str

    @classmethod
    def from_environment(cls) -> Server:
        server = cls(openai_url(), os.environ.get("OPENAI_API_KEY", ""))
        if urlsplit(server.url).scheme not in ("http", "https"):
            raise InfraError("OPENAI_BASE_URL must start with http:// or https://, and usually ends in /v1")
        if server.url == OPENAI_URL and not server.key:
            raise InfraError("set OPENAI_API_KEY, or OPENAI_BASE_URL for a server of your own")
        return server

    def hide_key(self, text: str) -> str:
        return text.replace(self.key, "[key]") if self.key else text

    def request(self, path: str, body: JsonObject | None = None, timeout: float = REQUEST_SEC) -> JsonObject:
        headers = {"Content-Type": "application/json", "User-Agent": "cooperative-game-evals"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        data = None if body is None else json.dumps(body).encode()
        handlers: list[urllib.request.BaseHandler] = [_NoRedirects()]
        if urlsplit(self.url).hostname in LOCAL:
            handlers.append(urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(*handlers)
        with opener.open(urllib.request.Request(self.url + path, data, headers), timeout=timeout) as reply:
            answer = json.loads(reply.read())
        if not isinstance(answer, dict):
            raise ValueError("the reply is not a JSON object")
        return answer


async def in_thread[T](work: Callable[[], T]) -> T:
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


def _pause(attempt: int, retry_after: str | None) -> float:
    try:
        wait = float(retry_after or "")
    except ValueError:
        wait = RETRY_SEC * 2**attempt
    return min(max(wait, 0.0), MAX_RETRY_SEC)


async def _hint(server: Server, message: str, model: str) -> str:
    """What to do about the refusals that beginners meet most."""
    if NO_TOOLS.search(message):
        return "Every task needs a model that supports tool calls, so choose another one"
    if TOOLS_OFF.search(message):
        return "Start the server with tool calls switched on: see docs/models.md"
    try:
        listed = await in_thread(lambda: server.request("/models", timeout=20))
        names = [str(entry["id"]) for entry in listed["data"]]
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return "Is OPENAI_BASE_URL right? It usually ends in /v1"
    if not names or model in names:
        return ""
    return (
        f"This server does not list a model called {model!r}. {suggest(model, names[:MODELS_SHOWN], names)}"
    )


async def complete(server: Server, body: JsonObject) -> JsonObject:
    """One answer from the model. Busy servers and dropped connections get a few more tries."""
    for attempt in range(RETRIES + 1):
        retry_after: str | None = None
        try:
            reply = await in_thread(lambda: server.request("/chat/completions", body))
        except urllib.error.HTTPError as error:
            message, code = _explain(error.read())
            if error.code in (400, 413) and (code == "context_length_exceeded" or FULL.search(message)):
                raise ContextFullError from error
            problem = f"the model server answered {error.code}: {message}"
            if error.code in (400, 404) and (hint := await _hint(server, message, str(body["model"]))):
                raise InfraError(server.hide_key(f"{problem}. {hint}")) from None
            if error.code not in RETRY_CODES or code == "insufficient_quota":
                raise InfraError(server.hide_key(problem)) from None
            retry_after = error.headers.get("Retry-After")
        except (OSError, http.client.HTTPException) as error:
            problem = f"the model server cannot be reached: {error}"
        except ValueError as error:
            raise InfraError(f"the model server sent something that is not an answer: {error}") from error
        else:
            if "error" in reply and not reply.get("choices"):
                raise InfraError(server.hide_key(f"the model server answered: {reply['error']}"))
            return reply
        if attempt < RETRIES:
            await asyncio.sleep(_pause(attempt, retry_after))
    raise InfraError(server.hide_key(problem))


def _function(spec: ToolSpec) -> JsonObject:
    return {
        "type": "function",
        "function": {"name": spec.name, "description": spec.description, "parameters": spec.input_schema},
    }


async def _answer(run: AgentRun, handler: Handler, tools: list[ToolSpec], call: JsonObject) -> ToolResult:
    """Carry out one call. Anything malformed goes back to the model as an error it can correct."""
    function = call.get("function") or {}
    name, raw = str(function.get("name", "")), function.get("arguments")
    arguments: JsonObject = {}
    problem: str | None = None
    try:
        parsed = json.loads(raw) if isinstance(raw, str) and raw.strip() else raw or {}
    except (ValueError, RecursionError):
        parsed, problem = {}, "the arguments are not valid JSON"
    if isinstance(parsed, dict):
        arguments = parsed
    else:
        problem = "the arguments must be a JSON object"
    run.transcript.append({"role": "assistant", "tool": name, "arguments": arguments})
    problem = refusal(tools, name, None if problem else arguments) or problem
    if problem is None:
        return await call_tool(run, handler, name, arguments)
    run.tool_calls += 1
    refused = ToolResult((TextContent(f"Nothing was done: {problem}."),), is_error=True)
    note_result(run, name, arguments, refused)
    return refused


def _tool_messages(answers: list[tuple[str, ToolResult]]) -> list[JsonObject]:
    """Tool messages can only hold text, so pictures follow in one message from the user."""
    messages: list[JsonObject] = []
    pictures: list[JsonObject] = []
    for call_id, result in answers:
        lines = [c.text for c in result.content if isinstance(c, TextContent)]
        for image in (c for c in result.content if isinstance(c, ImageContent)):
            url = f"data:{image.mime_type};base64,{image.data_base64}"
            pictures.append({"type": "image_url", "image_url": {"url": url}})
            lines.append(f"[picture {len(pictures)} is in the next message]")
        text = ("Error: " if result.is_error else "") + "\n".join(lines)
        messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
    if pictures:
        note = {"type": "text", "text": f"The {len(pictures)} picture(s) from your tool calls, in order:"}
        messages.append({"role": "user", "content": [note, *pictures]})
    return messages


def _message(reply: JsonObject) -> JsonObject:
    try:
        return dict(reply["choices"][0]["message"])
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise InfraError("the model server sent a reply without a message") from error


async def run_agent(
    run: AgentRun, *, model: str, effort: str | None, prompt: str, tools: list[ToolSpec], handler: Handler,
    max_turns: int,
) -> None:  # fmt: skip
    server = Server.from_environment()
    messages: list[JsonObject] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    run.transcript.append({"role": "user", "text": prompt})
    body: JsonObject = {"model": model, "messages": messages, "tools": [_function(t) for t in tools]}
    if effort:
        body["reasoning_effort"] = effort
    while run.turns < max_turns:
        try:
            reply = await complete(server, body)
        except ContextFullError:
            if not run.turns:
                raise InfraError("the task's prompt alone does not fit this model's context") from None
            run.transcript.append({"role": "harness", "text": "Stopped: the model's context is full."})
            return
        message = _message(reply)
        run.turns += 1
        usage = reply.get("usage") or {}
        run.input_tokens += int(usage.get("prompt_tokens") or 0)
        run.output_tokens += int(usage.get("completion_tokens") or 0)
        text, calls = message.get("content"), list(message.get("tool_calls") or ())
        if isinstance(text, str) and text.strip():
            run.final_message = text
            run.transcript.append({"role": "assistant", "text": text})
        if not calls:
            return
        for number, call in enumerate(calls):
            # Some servers leave the id out, but the answer has to name one.
            call["id"] = str(call.get("id") or f"call_{run.turns}_{number}")
        messages.append({"role": "assistant", "content": text, "tool_calls": calls})
        messages += _tool_messages([(c["id"], await _answer(run, handler, tools, c)) for c in calls])
