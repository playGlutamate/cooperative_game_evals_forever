"""Small games for several players, for the tests. `client` and `server` are the two halves of a third one."""

import json
import os
import socket
import sys
import threading

from playtester.adapters.python.playtester_adapter import Refused, serve

STEP = {"name": "step", "arguments": {"type": "object", "properties": {"by": {"type": "integer"}}}}


class Race:
    """No turns: whoever is first at 10 wins."""

    name = "Race"
    players = ("red", "blue")
    actions = (STEP, {"name": "crash"})

    def __init__(self):
        self.reset()

    def reset(self, seed=0):
        self.at = {"red": 0, "blue": 0}
        self.order = []

    def act(self, name, arguments, player):
        self.at[player] += arguments.get("by", 1)
        self.order.append(player)

    def observe(self, player):
        best = max(self.at.values())
        status = "playing" if best < 10 else "won" if self.at[player] == best else "lost"
        return {"text": f"red {self.at['red']}, blue {self.at['blue']}", "status": status}


class Count(Race):
    """Turns: they count to 6 together."""

    name = "Count"

    def reset(self, seed=0):
        self.number, self.now = 0, "red"

    def act(self, name, arguments, player):
        if player != self.now:
            raise Refused("It is not your turn.")
        if arguments.get("by", 1) != 1:
            raise Refused("One at a time.")
        self.number += 1
        self.now = "blue" if player == "red" else "red"

    def observe(self, player):
        done = self.number >= 6
        return {"text": f"count {self.number}", "status": "won" if done else "playing", "turn": [self.now]}


PORT = int(os.environ.get("GAME_PORT", "7777"))


def server():
    """Keeps one number, over TCP and UDP, as many games do."""
    total = {"value": 0}
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", PORT))

    def datagrams():
        while True:
            data, sender = udp.recvfrom(100)
            udp.sendto(b"pong " + data, sender)

    threading.Thread(target=datagrams, daemon=True).start()
    with socket.create_server(("127.0.0.1", PORT)) as listener:
        print("listening", flush=True)
        while True:
            connection, _ = listener.accept()
            with connection, connection.makefile("rw") as stream:
                total["value"] += json.loads(stream.readline())["add"]
                stream.write(json.dumps(total) + "\n")


class Client:
    name = "Client"
    actions = (STEP,)
    me = os.environ.get("PLAYTESTER_PLAYER", "nobody")

    def _ask(self, add):
        with socket.create_connection(("127.0.0.1", PORT), timeout=5) as connection:
            with connection.makefile("rw") as stream:
                stream.write(json.dumps({"add": add}) + "\n")
                stream.flush()
                return json.loads(stream.readline())["value"]

    def reset(self, seed=0):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.settimeout(5)
            udp.sendto(self.me.encode(), ("127.0.0.1", PORT))
            self.heard = udp.recv(100).decode()

    def act(self, name, arguments):
        self._ask(arguments.get("by", 1))

    def observe(self):
        return {"text": f"{self.me}: {self.heard}, total {self._ask(0)}"}


if __name__ == "__main__":
    server() if sys.argv[1] == "server" else serve(Client())
