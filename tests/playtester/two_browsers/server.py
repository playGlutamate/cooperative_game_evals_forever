"""The server of a small web game for two: it serves the page and keeps who stands where."""

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

players: dict[str, int] = {}


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        address = urlsplit(self.path)
        if address.path != "/move":
            return super().do_GET()
        asked = parse_qs(address.query)
        me = asked["me"][0]
        players[me] = players.get(me, 0) + int(asked["by"][0])
        body = json.dumps(players).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return None

    def log_message(self, *_):
        pass


ThreadingHTTPServer(("127.0.0.1", int(os.environ["GAME_PORT"])), Handler).serve_forever()
