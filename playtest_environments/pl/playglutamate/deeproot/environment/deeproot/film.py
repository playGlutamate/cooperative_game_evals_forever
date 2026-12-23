"""Records a run as one JSON file, `deeproot-film/1`, which a browser shows without knowing any rules.

Positions are the middle of the feet, in blocks. Yaw is in degrees: 0 looks north (-z) and 90 east (+x).
There is one frame for each step, and frame 0 is the start.
"""

from __future__ import annotations

from itertools import groupby

from deeproot.blocks import LAYER, PALETTE, ROW, SX, SY, SZ
from deeproot.engine import Game, Player
from interfaces.serialization import JsonObject

FILM_SCHEMA = "deeproot-film/1"
FAR = 26  # creatures further away than this are left out


class Recorder:
    """Watches a game that somebody else plays. Call `frame()` after every step."""

    def __init__(self, game: Game) -> None:
        self._game = game
        self._start = [[block, len(list(run))] for block, run in groupby(game.blocks)]
        self._carried: list[dict[str, int] | None] = [None] * len(game.players)
        self._frames: list[JsonObject] = []
        self.frame()

    def frame(self) -> None:
        game = self._game
        p = game.players[0]
        frame: JsonObject = {
            "step": game.step_count,
            "day": round(game.day, 4),
            "player": self._look(p),
            "mobs": [
                {
                    "id": m.id,
                    "kind": m.kind,
                    "pos": [m.x + 0.5, m.y, m.z + 0.5],
                    "yaw": m.yaw,
                    "health": m.health,
                    "act": m.act,
                }
                for m in game.mobs
                if any(abs(m.x - q.x) <= FAR and abs(m.z - q.z) <= FAR for q in game.players)
            ],
        }
        if game.changed:
            last = dict(game.changed)
            frame["set"] = [[i % ROW, i // LAYER, i // ROW % SZ, block] for i, block in last.items()]
        if game.events:
            frame["events"] = [dict(e) for e in game.events]
        if game.together:
            frame["players"] = [self._look(q) | self._extras(q, n) for n, q in enumerate(game.players)]
            if game.shell_open:
                frame["shell"] = "open"
        for number, q in enumerate(game.players):
            if q.inventory == self._carried[number]:
                continue
            self._carried[number] = dict(q.inventory)
            if number == 0:
                frame["inventory"] = dict(q.inventory)
            if game.together:
                frame["players"][number]["inventory"] = dict(q.inventory)
        self._frames.append(frame)

    def _extras(self, p: Player, number: int) -> JsonObject:
        """Films of several players also show what somebody works on, and words in the step they are said."""
        found: JsonObject = {}
        i = p.grip if p.act == "hold" else p.target if p.act == "mine" else -1
        if i >= 0:
            found["target"] = [i % ROW, i // LAYER, i // ROW % SZ]
        for event in self._game.events:
            if event["kind"] == "say" and event["player"] == number:
                found["said"] = event["text"]
        return found

    @staticmethod
    def _look(p: Player) -> JsonObject:
        return {
            "pos": [p.x + 0.5, p.y, p.z + 0.5],
            "yaw": p.yaw,
            "pitch": p.pitch,
            "health": p.health,
            "food": p.food,
            "held": p.held,
            "act": p.act,
        }

    def film(self) -> JsonObject:
        game = self._game
        return {
            "schema": FILM_SCHEMA,
            "seed": game.seed,
            "size": [SX, SY, SZ],
            **({"player_count": len(game.players)} if game.together else {}),
            "palette": list(PALETTE),
            "blocks": self._start,
            "frames": self._frames,
            "result": {
                "status": game.status,
                "steps": game.step_count,
                "milestones": list(game.milestones),
            },
        }
