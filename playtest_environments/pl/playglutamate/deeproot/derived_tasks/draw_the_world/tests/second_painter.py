"""A second painter, one pixel at a time and without NumPy, written from `instruction.md` alone.

It is slow. It is here to show that the instruction says all there is to know.
"""

import json
import math
from collections import deque
from pathlib import Path

TABLE = json.loads((Path(__file__).resolve().parents[1] / "task" / "workspace" / "blocks.json").read_text())
HORIZON, DEEP_WATER = (198, 222, 236), (38, 98, 142)
NEIGHBOURS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def clamp(t, lo, hi):
    return max(lo, min(hi, t))


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b, strict=True))


def dot(a, b):
    return sum(p * q for p, q in zip(a, b, strict=True))


def unit(a):
    size = math.sqrt(dot(a, a))
    return tuple(p / size for p in a)


class SecondPainter:
    def __init__(self, world):
        self.size = tuple(world["size"][k] for k in "xyz")
        wide, _, deep = self.size
        self.cells = {}
        place = 0
        for number, count in world["blocks"]:
            look = TABLE[world["palette"][number]]
            if look["kind"] != "clear":
                for n in range(place, place + count):
                    self.cells[n % wide, n // (wide * deep), n // wide % deep] = look
            place += count
        self.lamp = {}
        waiting = deque()
        for cell, look in self.cells.items():
            if "glow" in look:
                self.lamp[cell] = look["glow"]
                waiting.append(cell)
        while waiting:
            cell = waiting.popleft()
            level = self.lamp[cell] - 1
            for way in NEIGHBOURS:
                beside = tuple(a + b for a, b in zip(cell, way, strict=True))
                inside = all(0 <= a < b for a, b in zip(beside, self.size, strict=True))
                if inside and not self.solid(beside) and level > self.lamp.get(beside, 0):
                    self.lamp[beside] = level
                    waiting.append(beside)

    def solid(self, cell):
        look = self.cells.get(cell)
        return look is not None and look["kind"] == "solid"

    def follow(self, start, cell, d):
        """The solid cell that is met, the way out of the face, how far away it is, and the water passed."""
        cell, wet, now = list(cell), 0.0, 0.0
        while True:
            crossings = []
            for axis in range(3):
                if d[axis] > 0:
                    crossings.append(((cell[axis] + 1 - start[axis]) / d[axis], axis))
                elif d[axis] < 0:
                    crossings.append(((cell[axis] - start[axis]) / d[axis], axis))
            then, axis = min(crossings)
            look = self.cells.get(tuple(cell))
            if look and look["kind"] == "water":
                wet += then - now
            now = then
            step = 1 if d[axis] > 0 else -1
            cell[axis] += step
            if self.solid(tuple(cell)):
                outward = [0, 0, 0]
                outward[axis] = -step
                return tuple(cell), tuple(outward), now, wet
            if (step > 0 and cell[axis] >= self.size[axis]) or (step < 0 and cell[axis] < 0):
                return None, None, None, wet

    def pixel(self, camera, column, row):
        yaw, pitch = math.radians(camera["yaw"]), math.radians(camera["pitch"])
        ahead = (math.sin(yaw) * math.cos(pitch), math.sin(pitch), -math.cos(yaw) * math.cos(pitch))
        right = (math.cos(yaw), 0, math.sin(yaw))
        up = (
            right[1] * ahead[2] - right[2] * ahead[1],
            right[2] * ahead[0] - right[0] * ahead[2],
            right[0] * ahead[1] - right[1] * ahead[0],
        )
        width, height, r = camera["width"], camera["height"], math.tan(math.radians(camera["fov"]) / 2)
        u = ((column + 0.5) * 2 / width - 1) * r * width / height
        v = (1 - (row + 0.5) * 2 / height) * r
        d = unit(tuple(a + u * b + v * c for a, b, c in zip(ahead, right, up, strict=True)))
        s, eye = unit(camera["sun"]), (camera["x"], camera["y"], camera["z"])
        met, outward, far, wet = self.follow(eye, [math.floor(p) for p in eye], d)
        colour = self.sky(d, s) if met is None else self.face(met, outward, far, eye, d, s)
        colour = mix(colour, DEEP_WATER, min(wet / 8, 0.85))
        return tuple(math.floor(c + 0.5) for c in colour)

    def sky(self, d, s):
        if dot(d, s) > 0.999:
            return (255, 246, 214)
        if d[1] >= 0:
            return mix(HORIZON, (70, 128, 204), clamp(1.5 * d[1], 0, 1))
        return mix(HORIZON, (38, 40, 74), clamp(-3 * d[1], 0, 1))

    def face(self, met, outward, far, eye, d, s):
        look = self.cells[met]
        front = tuple(a + b for a, b in zip(met, outward, strict=True))
        colour = look["colour"]
        if "glow" not in look:
            is_open = not any(self.solid((front[0], y, front[2])) for y in range(front[1] + 1, self.size[1]))
            shone = False
            if dot(outward, s) > 0:
                hit = tuple(p + q * far for p, q in zip(eye, d, strict=True))
                shone = self.follow(hit, front, s)[0] is None
            light = min(1, 0.25 + 0.2 * is_open + 0.55 * shone + 0.6 * self.lamp.get(front, 0) / 15)
            side = {(0, 1, 0): 1, (0, -1, 0): 0.5}.get(outward, 0.7 if outward[0] else 0.85)
            colour = tuple(c * side * light for c in colour)
        return mix(colour, HORIZON, clamp((far - 20) / 80, 0, 0.8))

    def draw(self, camera):
        return [
            [self.pixel(camera, column, row) for column in range(camera["width"])]
            for row in range(camera["height"])
        ]
