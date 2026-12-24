"""Lantern, a tiny game in plain Python: find the key and reach the door before the oil runs out.

`python -m playtester.examples.lantern` speaks the protocol if a tester started it. Otherwise you play in the
terminal.
"""

from __future__ import annotations

import random
import struct
import zlib
from typing import Any

from playtester.adapters.python.playtester_adapter import Refused, serve

SIZE = 7
OIL = 30
STEPS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
Place = tuple[int, int]


class Lantern:
    """You are in a dark cave.

    Find the key, then the door. Each step burns oil, and your lantern lights one step.
    """

    name = "Lantern"
    replay = True
    version = "1"
    actions = (
        {
            "name": "move",
            "description": "Walk one step. Costs one drop of oil",
            "arguments": {
                "type": "object",
                "properties": {"direction": {"type": "string", "enum": list(STEPS)}},
                "required": ["direction"],
            },
        },
        {
            "name": "listen",
            "description": "Hear how far away the key or the door is, and where. Costs three drops of oil",
        },
    )

    def __init__(self) -> None:
        self.reset(0)

    def reset(self, seed: int = 0) -> None:
        dice = random.Random(seed)
        while True:
            places = [(x, y) for x in range(SIZE) for y in range(SIZE)]
            dice.shuffle(places)
            self.me, self.key, self.door = places[:3]
            self.walls = set(places[3:13])
            way = _steps(self.me, self.key, self.walls), _steps(self.key, self.door, self.walls)
            if None not in way and 8 <= sum(filter(None, way)) <= OIL // 2:
                break
        self.oil = OIL
        self.has_key = False
        self.seen: set[Place] = set()
        self.news: list[str] = []
        self._look()

    def _look(self) -> None:
        x, y = self.me
        self.seen |= {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}

    def act(self, name: str, arguments: dict[str, Any]) -> None:
        self.news = []
        if name == "listen":
            self.oil -= 3
            goal, sound = (self.door, "The wind at the door") if self.has_key else (self.key, "The key's hum")
            far = abs(goal[0] - self.me[0]) + abs(goal[1] - self.me[1])
            across, down = goal[0] - self.me[0], goal[1] - self.me[1]
            sides = [
                ("right" if across > 0 else "left", abs(across)),
                ("down" if down > 0 else "up", abs(down)),
            ]
            where = max(sides, key=lambda side: side[1])[0]
            self.news.append(f"{sound} is {far} steps away, mostly {where}.")
        else:
            dx, dy = STEPS[arguments["direction"]]
            there = (self.me[0] + dx, self.me[1] + dy)
            if there in self.walls or not (0 <= there[0] < SIZE and 0 <= there[1] < SIZE):
                raise Refused("There is rock in the way.")
            self.me = there
            self.oil -= 1
            self._look()
            if there == self.key and not self.has_key:
                self.has_key = True
                self.news.append("You picked up the key.")
            elif there == self.door and not self.has_key:
                self.news.append("You stand at the door, but it is locked. You need the key.")

    def _status(self) -> str:
        if self.has_key and self.me == self.door:
            return "won"
        return "lost" if self.oil <= 0 else "playing"

    def observe(self) -> dict[str, Any]:
        rows = ["".join(self._sign((x, y)) for x in range(SIZE)) for y in range(SIZE)]
        ends = {"won": "The door opens. You are out!", "lost": "The light goes out."}
        status = self._status()
        text = "\n".join([*rows, f"Oil: {max(self.oil, 0)}. Key: {'yes' if self.has_key else 'no'}."])
        if status == "playing":
            text += "\n@ you, # rock, k key, D door, . floor, ? dark"
            if self.me == self.door:
                text += "\nYou stand on the locked door."
        else:
            text += "\n" + ends[status]
        return {"text": text, "status": status, "events": self.news}

    def state(self) -> dict[str, Any]:
        return {"me": self.me, "key": self.key, "door": self.door, "oil": self.oil}

    def _sign(self, place: Place) -> str:
        if place == self.me:
            return "@"
        if place not in self.seen:
            return "?"
        if place in self.walls:
            return "#"
        if place == self.key and not self.has_key:
            return "k"
        return "D" if place == self.door else "."

    def screenshot(self) -> bytes:
        colours = {
            "@": (255, 214, 102),
            "?": (12, 12, 20),
            "#": (84, 78, 96),
            "k": (120, 220, 255),
            "D": (150, 90, 50),
            ".": (46, 42, 58),
        }
        rows = [[colours[self._sign((x, y))] for x in range(SIZE)] for y in range(SIZE)]
        return png(rows, scale=48)


def _steps(start: Place, goal: Place, walls: set[Place]) -> int | None:
    distance, edge = {start: 0}, [start]
    while edge:
        x, y = edge.pop(0)
        for dx, dy in STEPS.values():
            there = (x + dx, y + dy)
            if there not in distance and there not in walls and min(there) >= 0 and max(there) < SIZE:
                distance[there] = distance[x, y] + 1
                edge.append(there)
    return distance.get(goal)


def png(rows: list[list[tuple[int, int, int]]], scale: int) -> bytes:
    """A picture made of squares, without any package."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    lines = [b"\0" + b"".join(bytes(colour) * scale for colour in row) for row in rows for _ in range(scale)]
    head = struct.pack(">IIBBBBB", len(rows[0]) * scale, len(rows) * scale, 8, 2, 0, 0, 0)
    body = chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(b"".join(lines))) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + body


def _play_in_terminal(game: Lantern) -> None:
    while True:
        seen = game.observe()
        print("\n".join([*seen["events"], seen["text"]]))
        if seen["status"] != "playing":
            return
        word = input("up, down, left, right or listen: ").strip()
        try:
            if word == "listen":
                game.act("listen", {})
            elif word in STEPS:
                game.act("move", {"direction": word})
        except Refused as refusal:
            print(refusal)


if __name__ == "__main__":
    lantern = Lantern()
    if not serve(lantern):
        _play_in_terminal(lantern)
