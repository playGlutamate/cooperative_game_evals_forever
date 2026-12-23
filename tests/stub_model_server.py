"""A stand-in for an OpenAI-compatible server. It is not a model: it plays back replies that a test wrote."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def says(text=None, *calls, **message):
    """A reply with text, tool calls as (name, arguments), or both. Text arguments are sent as they are."""
    listed = [
        {
            "id": f"id_{number}",
            "type": "function",
            "function": {"name": name, "arguments": a if isinstance(a, str) else json.dumps(a)},
        }
        for number, (name, a) in enumerate(calls)
    ]
    body = {"role": "assistant", "content": text, **({"tool_calls": listed} if listed else {}), **message}
    return 200, {"choices": [{"message": body}], "usage": {"prompt_tokens": 10, "completion_tokens": 2}}


class StubServer:
    """`replies` are (status, body) or (status, body, headers), used in order. The last one repeats."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.headers = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                stub.headers.append(dict(self.headers))
                self._reply(*stub._next())

            def do_POST(self):
                stub.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.do_GET()

            def _reply(self, status, body, headers=None):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                for name, value in (headers or {}).items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}/v1"

    def _next(self):
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *error):
        self._server.shutdown()
        self._server.server_close()
