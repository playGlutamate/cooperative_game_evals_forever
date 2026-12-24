"""A server that speaks as much of OpenAI's API as a playtest needs, and answers from a script."""

import json
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Gets the body of the request, and returns the message to answer with, or a status and an error.
Brain = Callable[[dict], dict | tuple[int, str]]


def call(name: str, **arguments: object) -> dict:
    return {"type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


def says(text: str = "", *calls: dict) -> dict:
    message: dict = {"role": "assistant", "content": text or None}
    if calls:
        message["tool_calls"] = [{**c, "id": f"c{n}"} for n, c in enumerate(calls)]
    return message


def turn(body: dict) -> int:
    """How often the model has answered in this conversation already."""
    return sum(m["role"] == "assistant" for m in body["messages"])


def one_after_the_other(*messages: dict) -> Brain:
    return lambda body: messages[min(turn(body), len(messages) - 1)]


class FakeModel:
    """`with FakeModel(brain) as server:` listens on this machine. `requests` holds what it was asked."""

    def __init__(self, brain: Brain, tokens: tuple[int, int] = (100, 20), name: str = "") -> None:
        self.requests: list[dict] = []
        self.headers: list[dict] = []
        self.named = {"model": name} if name else {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: object) -> None:
                pass

            def do_GET(self) -> None:
                self.answer(200, {"data": [{"id": "small-one"}]})

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.requests.append(body)
                outer.headers.append(dict(self.headers))
                said = brain(body)
                if isinstance(said, tuple):
                    self.answer(said[0], {"error": {"message": said[1]}})
                    return
                usage = {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]}
                self.answer(200, {"choices": [{"message": said}], "usage": usage, **outer.named})

            def answer(self, status: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/v1"

    def __enter__(self) -> "FakeModel":
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
