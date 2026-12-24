"""Deeproot for `playtester`: an AI player gets the page of `live.py`, as a person does.

    uv run playtester run --settings <this game>/environment/playtester.toml

`playtester` starts this file. It serves the page on a free port, so that several can play at once, and hands
it to `playtester.screen`, which shows it to the player. The actions are coarser than keys, but each is
made of the game's own steps. The transcript keeps them under `state`, and `playtest_film.py` makes
a film of them.
"""

from __future__ import annotations

import os
import sys
import threading
from collections import deque
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import live
from deeproot.blocks import AIR, EMBER, ID, LAYER, PALETTE, ROW, SOLID, WATER
from deeproot.engine import DIRECTIONS, STRIKE

WEB = Path(__file__).resolve().parent
DEFAULT_SEED = 7
SIZE = "960x540"
FAR = 40  # the most blocks to walk to the mark at once
CHASE = 24  # the most steps after one creature
SAFE_FALL = 3
STATIONS = {ID["workbench"], ID["furnace"]}
LIFTS = ("dirt", "sand", "stone", "log", "plank")  # what goes under the feet, the least precious first
AROUND = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]

type Cell = tuple[int, int, int]


class PlaytestSession(live.Session):
    """A live game that also takes orders: one order is several steps, and stops when something happens."""

    def restart(self, seed: int, *, together: bool = False) -> None:
        super().restart(seed, together=together)
        self.taken: list[dict[str, Any]] = []
        self.games = getattr(self, "games", 0) + 1
        self.told = ""
        self.begun = 0
        self._frames: list[dict[str, Any]] = []
        self._news: list[str] = []
        self._halt = False

    def page(self) -> str:
        """Whoever opens the page is a new player, in the same world."""
        self.restart(self.game.seed)
        script = (WEB / "playtest.js").read_text(encoding="utf-8")
        return super().page().replace("</body>", f"<script>\n{script}</script>\n</body>")

    def step(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self.taken.append({"name": name, "args": args} if args else {"name": name})
        return super().step(name, args)

    def news(self) -> dict[str, Any]:
        order = {
            "game": self.games,
            "seed": self.game.seed,
            "from": self.begun,
            "actions": self.taken[self.begun :],
        }
        return super().news() | {"order": order, "said": self.told}

    # --- Orders -------------------------------------------------------------------------------------------

    def order(self, name: str, args: dict[str, Any]) -> list[dict[str, Any]]:
        orders = {
            "walk": self._walk, "go": self._go, "dig": self._dig, "place": self._put, "climb": self._climb,
            "craft": self._craft, "attack": self._attack, "eat": self._eat, "wait": self._pass,
            "plant": self._plant,
        }  # fmt: skip
        if name not in orders:
            raise ValueError(f"unknown order {name!r}")
        self.begun, self._frames, self._news, self._halt, self.message = len(self.taken), [], [], False, ""
        words = orders[name](**args) if self.game.status == "playing" else "The game is over."
        self.told = " ".join([words, *self._news])
        return self._frames

    @property
    def here(self) -> Cell:
        p = self.game.players[0]
        return p.x, p.y, p.z

    def _do(self, name: str, **args: Any) -> bool:
        """One step. False if it was refused."""
        before = self.game.players[0].health
        frame = self.step(name, args)
        self._frames.append(frame)
        for event in frame.get("events", ()):
            if event["kind"] == "milestone":
                self._news.append(f"Milestone: {event['name'].replace('_', ' ')}!")
            elif event["kind"] in {"dusk", "dawn"}:
                self._news.append("Night falls." if event["kind"] == "dusk" else "The sun rises.")
                self._halt = True
        lost = before - self.game.players[0].health
        if lost > 0:
            by = next((e["by"] for e in frame.get("events", ()) if e["kind"] == "hurt"), "something")
            self._halt = True
            self._news.append(f"You lost {lost} health: {by.replace('_', ' ')}.")
        return bool(frame["done"])

    @property
    def _stopped(self) -> bool:
        return self.game.status != "playing" or self._halt

    def _block(self, cell: Cell) -> int:
        x, y, z = cell
        return self.game.blocks[x + ROW * z + LAYER * y] if self.game._inside(cell) else ID["bedstone"]

    def _why(self) -> str:
        words = self.message.replace("_", " ")
        return f"{words[:1].upper()}{words[1:]}." if words else ""

    def _drop(self, x: int, y: int, z: int) -> int:
        """How far somebody falls whose feet get here."""
        fall = 0
        while not SOLID[self._block((x, y - 1 - fall, z))] and self._block((x, y - fall, z)) != WATER:
            fall += 1
        return fall

    def _next(self, cell: Cell, way: str) -> Cell | None:
        """Where a step leads, by the game's own rules, or None if it is blocked or hurts."""
        dx, dz, _ = DIRECTIONS[way]
        x, y, z = cell[0] + dx, cell[1], cell[2] + dz
        if SOLID[self._block((x, y, z))]:
            if SOLID[self._block((cell[0], y + 2, cell[2]))]:
                return None
            y += 1
        if SOLID[self._block((x, y, z))] or SOLID[self._block((x, y + 1, z))]:
            return None
        fall = self._drop(x, y, z)
        spot = x, y - fall, z
        return None if fall > SAFE_FALL or self._block(spot) == EMBER else spot

    def _settle(self) -> None:
        """Falls to the ground."""
        while not self._stopped and self._drop(*self.here):
            self._do("wait")

    def _walk(self, way: str, blocks: int = 4) -> str:
        if way not in DIRECTIONS:
            raise ValueError("no such direction")
        walked = 0
        for _ in range(min(int(blocks), 12)):
            x, y, z = self.here
            dx, dz, _yaw = DIRECTIONS[way]
            there = (x + dx, y, z + dz)
            if not SOLID[self._block(there)] and self._drop(*there) > SAFE_FALL:
                return f"You walked {walked} blocks. There is a deep drop ahead, and falling would hurt."
            if not self._do("move", dir=way):
                return f"You walked {walked} blocks. {self._obstacle(there)}"
            walked += 1
            self._settle()
            if self._stopped:
                break
        return f"You walked {walked} blocks."

    def _obstacle(self, there: Cell) -> str:
        if self.message != "blocked":
            return self._why()
        x, y, z = there
        found = next((b for up in (1, 0, 2) if SOLID[b := self._block((x, y + up, z))]), AIR)
        return f"{PALETTE[found].replace('_', ' ').capitalize()} is in the way."

    def _reaches(self, feet: Cell, at: Cell) -> bool:
        gap = (at[0] - feet[0]) ** 2 + (at[1] - feet[1] - 1) ** 2 + (at[2] - feet[2]) ** 2
        return gap <= live.REACH

    def _go(self, at: list[int]) -> str:
        goal = at[0], at[1], at[2]
        if self._reaches(self.here, goal):
            return "The mark is in reach."
        came: dict[Cell, tuple[Cell, str] | None] = {self.here: None}
        queue, best = deque([(self.here, 0)]), self.here
        while queue:
            cell, far = queue.popleft()
            if self._gap(cell, goal) < self._gap(best, goal):
                best = cell
            if self._reaches(cell, goal):
                best = cell
                break
            for way in DIRECTIONS if far < FAR else ():
                spot = self._next(cell, way)
                if spot is not None and spot not in came:
                    came[spot] = cell, way
                    queue.append((spot, far + 1))
        ways: list[str] = []
        cell = best
        while (step := came[cell]) is not None:
            cell = step[0]
            ways.append(step[1])
        for way in reversed(ways):
            if not self._do("move", dir=way):
                return f"You stopped on the way. {self._why()}"
            self._settle()
            if self._stopped:
                return "You stopped on the way."
        if self._reaches(self.here, goal):
            return "You stand at the mark, and can reach it."
        return "You got as near as you can walk. The mark is not in reach."

    @staticmethod
    def _gap(a: Cell, b: Cell) -> int:
        return sum((p - q) ** 2 for p, q in zip(a, b, strict=True))

    def _break(self, cell: Cell) -> bool:
        """Works on one block until it breaks."""
        block = self._block(cell)
        while self._block(cell) == block:
            if not self._do("mine", at=list(cell)) or self._stopped:
                break
        return self._block(cell) != block

    def _dig(self, where: str, blocks: int = 1, at: list[int] | None = None) -> str:
        blocks, got = min(int(blocks), 8), []
        if where == "mark":
            if at is None:
                raise ValueError("which block?")
            got = self._dig_kind((at[0], at[1], at[2]), blocks)
        elif where in DIRECTIONS:
            got = self._tunnel(where, blocks)
        elif where in {"down", "up"}:
            got = self._shaft(where, blocks)
        else:
            raise ValueError("no such place")
        words = ", ".join(f"{got.count(b)} {PALETTE[b].replace('_', ' ')}" for b in dict.fromkeys(got))
        return " ".join(filter(None, [f"You broke {words}." if words else "Nothing broke.", self._why()]))

    def _dig_kind(self, first: Cell, blocks: int) -> list[int]:
        kind, todo, seen, got = self._block(first), deque([first]), {first}, []
        while todo and len(got) < blocks and not self._stopped:
            cell = todo.popleft()
            if cell != first and not self._reaches(self.here, cell):
                continue
            if not self._break(cell):
                if cell == first:
                    break
                continue
            got.append(kind)
            for a, b, c in AROUND:
                beside = cell[0] + a, cell[1] + b, cell[2] + c
                if beside not in seen and self._block(beside) == kind:
                    seen.add(beside)
                    todo.append(beside)
        if got and self.message in {"out of reach", "buried: clear a block beside it first"}:
            self.message = ""
        return got

    def _tunnel(self, way: str, blocks: int) -> list[int]:
        got: list[int] = []
        dx, dz, _ = DIRECTIONS[way]
        for _ in range(blocks):
            x, y, z = self.here
            for up in (1, 0):
                cell = x + dx, y + up, z + dz
                block = self._block(cell)
                if SOLID[block]:
                    if not self._break(cell):
                        return got
                    got.append(block)
                if self._stopped:
                    return got
            if self._drop(x + dx, y, z + dz) > SAFE_FALL:
                self.message = "there is a deep drop behind it"
                return got
            if not self._do("move", dir=way):
                return got
            self._settle()
            if self._stopped:
                return got
        return got

    def _shaft(self, where: str, blocks: int) -> list[int]:
        got: list[int] = []
        for _ in range(blocks):
            x, y, z = self.here
            cell = (x, y - 1, z) if where == "down" else (x, y + 2 + len(got), z)
            block = self._block(cell)
            if block in STATIONS and where == "down":
                self.message = f"you stand on your {PALETTE[block]}. Step aside to dig"
                return got
            if where == "down" and (
                self._drop(x, y - 1, z) > SAFE_FALL or self._block((x, y - 2, z)) == EMBER
            ):
                self.message = "below that block is a deep drop or ember"
                return got
            if not SOLID[block]:
                self.message = "there is nothing to dig"
                return got
            if not self._break(cell):
                return got
            got.append(block)
            self._settle()
            if self._stopped:
                return got
        return got

    def _put(self, block: str, way: str) -> str:
        dx, dz, _ = DIRECTIONS[way]
        x, y, z = self.here
        for up in (0, 1, -1):
            cell = x + dx, y + up, z + dz
            if not SOLID[self._block(cell)] and any(
                SOLID[self._block((cell[0] + a, cell[1] + b, cell[2] + c))] for a, b, c in AROUND
            ):
                done = self._do("place", block=block, at=list(cell))
                return f"You put down the {block.replace('_', ' ')}." if done else self._why()
        return "There is no room for it there. Dig a gap first, or choose another side."

    def _climb(self, blocks: int = 3) -> str:
        climbed = 0
        for _ in range(min(int(blocks), 10)):
            x, y, z = self.here
            over = x, y + 2, z
            if SOLID[self._block(over)] and not self._break(over):
                return f"You climbed {climbed} blocks. {self._why()}"
            have = self.game.players[0].inventory
            block = next((name for name in LIFTS if have.get(name)), None)
            if block is None:
                return f"You climbed {climbed} blocks. No blocks in your bag are left to stand on."
            if self._stopped:
                break
            if not self._do("place", block=block, at=[x, y, z]):
                return f"You climbed {climbed} blocks. {self._why()}"
            climbed += 1
            if self._stopped:
                break
        return f"You climbed {climbed} blocks."

    def _craft(self, item: str, times: int = 1) -> str:
        made = 0
        while made < min(int(times), 8) and self._do("craft", item=item):
            made += 1
            if self._stopped:
                break
        name = item.replace("_", " ")
        return f"You crafted {name}{f' {made} times' if made > 1 else ''}." if made else self._why()

    def _attack(self) -> str:
        p = self.game.players[0]
        near = [
            m for m in self.game.mobs if m.kind != "glowmoth" and self._gap((m.x, m.y, m.z), self.here) < 150
        ]
        if not near:
            return "There is no creature near you."
        foe = min(near, key=lambda m: self._gap((m.x, m.y, m.z), self.here))
        name = foe.kind.replace("_", " ")
        for _ in range(CHASE):
            if foe not in self.game.mobs:
                return f"The {name} falls."
            dx, dy, dz = foe.x - p.x, foe.y - p.y - 1, foe.z - p.z
            if dx * dx + dz * dz + min(dy * dy, (dy + 1) ** 2) <= STRIKE:
                if not self._do("wait" if self.game.step_count < p.ready else "attack") and self._stopped:
                    break
            else:
                ways = [w for w in DIRECTIONS if self._next(self.here, w)]
                if not ways:
                    return f"You cannot get to the {name}."
                there = foe.x, foe.y, foe.z
                self._do(
                    "move",
                    dir=min(ways, key=lambda w: self._gap(self._next(self.here, w) or self.here, there)),
                )
            # Whoever fights goes on when hit, but not until death.
            if self.game.status != "playing" or p.health <= 6:
                break
        return f"The {name} falls." if foe not in self.game.mobs else f"The {name} still stands."

    def _eat(self) -> str:
        before = self.game.players[0].food
        return f"You ate. Food was {before}." if self._do("eat") else self._why()

    def _plant(self) -> str:
        return "The tree takes the heartseed." if self._do("plant") else self._why()

    def _pass(self, steps: int = 40) -> str:
        for passed in range(1, min(int(steps), 200) + 1):
            self._do("wait")
            if self._stopped:
                return f"{passed} steps passed."
        return f"{steps} steps passed, and nothing happened."


class PlaytestHandler(live.Handler):
    def _answer(self, path: str, data: dict[str, Any]) -> dict[str, Any] | None:
        if path != "/api/order":
            return super()._answer(path, data)
        session, name, args = self.server.session, data.get("name"), data.get("args") or {}
        if (
            not isinstance(session, PlaytestSession)
            or not isinstance(name, str)
            or not isinstance(args, dict)
        ):
            raise ValueError('expected {"name": string, "args": object}')
        return {"frames": session.order(name, args), "news": session.news()}


def make_server(seed: int, port: int = 0) -> live.LiveServer:
    server = live.LiveServer(port, PlaytestSession(seed))
    server.RequestHandlerClass = PlaytestHandler
    return server


def main() -> int:
    from playtester.screen.__main__ import main as show

    seed = int(os.environ.get("PLAYTESTER_SEED") or DEFAULT_SEED)
    with make_server(seed) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://{live.HOST}:{server.server_port}/?sharp"
        return show(["--url", url, "--size", SIZE, "--settle", "0.2", "--name", "Deeproot"])


if __name__ == "__main__":
    sys.exit(main())
