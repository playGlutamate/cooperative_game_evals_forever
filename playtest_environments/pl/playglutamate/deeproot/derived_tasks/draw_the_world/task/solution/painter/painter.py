"""Draws a world of blocks by the written rule: one ray for each pixel, all rays stepped at once."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

TABLE = json.loads(Path(__file__).with_name("blocks.json").read_text(encoding="utf-8"))
HORIZON, ZENITH, ABYSS = (np.array(c, float) for c in ((198, 222, 236), (70, 128, 204), (38, 40, 74)))
SUN, WATER = np.array([255, 246, 214], float), np.array([38, 98, 142], float)
SIDES = np.array([0.7, 1.0, 0.85])  # faces that look along x, y (the top) and z
BOTTOM = 0.5
STEPS = 400

type Array = np.ndarray[Any, Any]


def mix(a: Array, b: Array, part: Array) -> Array:
    return a + (b - a) * part[:, None]


class Painter:
    def __init__(self, world: dict[str, Any]) -> None:
        self.size = [world["size"][k] for k in "xyz"]
        wide, tall, deep = self.size
        ids, counts = np.array(world["blocks"]).T
        blocks = np.repeat(ids, counts).reshape(tall, deep, wide)
        looks = [TABLE[name] for name in world["palette"]]
        self.colour = np.array([look.get("colour", [0, 0, 0]) for look in looks], float)
        glow = np.array([look.get("glow", 0) for look in looks])
        self.glows = glow > 0
        solid = np.array([look["kind"] == "solid" for look in looks])[blocks]
        water = np.array([look["kind"] == "water" for look in looks])[blocks]
        # A border of nothing on every side, so that no ray needs to know where the world ends.
        self.blocks, self.solid, self.water = (np.pad(a, 1) for a in (blocks, solid, water))
        self.lamps = self._spread(np.pad(glow[blocks], 1))
        above = np.cumsum(self.solid[::-1], 0)[::-1] - self.solid
        self.open = above == 0

    def _spread(self, level: Array) -> Array:
        """Light loses 1 with every step to a neighbour, and does not enter solid blocks."""
        for _ in range(int(level.max(initial=0))):
            near = np.zeros_like(level)
            for axis in range(3):
                for way in (1, -1):
                    near = np.maximum(near, np.roll(level, way, axis))
            # The border is empty, so what `roll` carries round the world from one side to the other is 0
            # as long as the border itself is kept dark.
            level = np.where(self.solid, level, np.maximum(level, near - 1))
            for axis in range(3):
                edge = np.moveaxis(level, axis, 0)
                edge[0] = edge[-1] = 0
        return level

    def _walk(self, start: Array, ways: Array, cells: Array) -> tuple[Array, Array, Array, Array]:
        """For each ray: the solid block it meets or -1, the axis, the distance, and the water passed."""
        count = len(ways)
        met, side = np.full(count, -1), np.zeros(count, int)
        far, wet = np.full(count, np.inf), np.zeros(count)
        high, long, across = self.solid.shape
        limits, jumps = (across, high, long), (1, across * long, across)
        with np.errstate(divide="ignore"):
            each = np.abs(1 / ways)
        step = np.where(ways > 0, 1, -1)
        edges = (cells + (ways > 0) - start) / np.where(ways == 0, 1, ways)
        edges = np.where(ways == 0, np.inf, edges)
        live, at, gone = np.arange(count), cells + 1, np.zeros(count)
        solid, water = self.solid.reshape(-1), self.water.reshape(-1)
        for _ in range(STEPS):
            if not len(live):
                break
            axis = edges.argmin(1)
            line = np.arange(len(live))
            following = edges[line, axis]
            inside = np.ones(len(live), bool)
            for k in range(3):
                inside &= (at[:, k] >= 0) & (at[:, k] < limits[k])
            where = at[:, 0] * jumps[0] + at[:, 1] * jumps[1] + at[:, 2] * jumps[2]
            here = np.where(inside, where, 0)
            swim = water[here]
            wet[live[swim]] += (following - gone)[swim]
            at[line, axis] += step[line, axis]
            edges[line, axis] += each[line, axis]
            gone = following
            inside = np.ones(len(live), bool)
            leaving = np.zeros(len(live), bool)
            for k in range(3):
                inside &= (at[:, k] >= 0) & (at[:, k] < limits[k])
                leaving |= np.where(step[:, k] > 0, at[:, k] >= limits[k], at[:, k] < 0)
            where = at[:, 0] * jumps[0] + at[:, 1] * jumps[1] + at[:, 2] * jumps[2]
            hit = solid[np.where(inside, where, 0)]
            met[live[hit]], side[live[hit]], far[live[hit]] = where[hit], axis[hit], gone[hit]
            keep = ~(hit | leaving)
            live, at, step, each, edges, gone = (a[keep] for a in (live, at, step, each, edges, gone))
        return met, side, far, wet

    def _sky(self, ways: Array, sun: Array) -> Array:
        up = ways[:, 1]
        colour = np.where(
            up[:, None] >= 0,
            mix(HORIZON, ZENITH, np.clip(up * 1.5, 0, 1)),
            mix(HORIZON, ABYSS, np.clip(-up * 3, 0, 1)),
        )
        colour[ways @ sun > 0.999] = SUN
        return colour

    def draw(self, camera: dict[str, Any]) -> Array:
        width, height = camera["width"], camera["height"]
        yaw, pitch = np.radians(camera["yaw"]), np.radians(camera["pitch"])
        ahead = np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), -np.cos(yaw) * np.cos(pitch)])
        right = np.array([np.cos(yaw), 0, np.sin(yaw)])
        up = np.cross(right, ahead)
        reach = np.tan(np.radians(camera["fov"]) / 2)
        x = ((np.arange(width) + 0.5) * 2 / width - 1) * reach * width / height
        y = (1 - (np.arange(height) + 0.5) * 2 / height) * reach
        ways = (ahead + x[None, :, None] * right + y[:, None, None] * up).reshape(-1, 3)
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
        sun = np.array(camera["sun"], float)
        sun /= np.linalg.norm(sun)
        eye = np.tile(np.array([camera["x"], camera["y"], camera["z"]], float), (len(ways), 1))

        met, side, far, wet = self._walk(eye, ways, np.floor(eye).astype(int))
        colour = self._sky(ways, sun)
        rays = np.flatnonzero(met >= 0)
        colour[rays] = self._lit(met[rays], side[rays], far[rays], eye[rays], ways[rays], sun)
        colour = mix(colour, WATER, np.minimum(wet / 8, 0.85))
        picture: Array = np.floor(colour + 0.5).astype(np.uint8).reshape(height, width, 3)
        return picture

    def _lit(self, met: Array, side: Array, far: Array, eye: Array, ways: Array, sun: Array) -> Array:
        line = np.arange(len(met))
        kind = self.blocks.reshape(-1)[met]
        away = -np.sign(ways[line, side]).astype(int)
        front = np.stack(np.unravel_index(met, self.solid.shape), 1)[:, [2, 0, 1]]
        front[line, side] += away
        cell = front[:, 1], front[:, 2], front[:, 0]
        # The sun, if the face looks toward it and nothing solid is in between.
        shone = np.zeros(len(met))
        facing = np.flatnonzero(away * sun[side] > 0)
        points = eye + ways * far[:, None]
        blocked, *_ = self._walk(points[facing], np.tile(sun, (len(facing), 1)), front[facing] - 1)
        shone[facing] = blocked < 0
        light = 0.25 + 0.2 * self.open[cell] + 0.55 * shone + 0.6 * self.lamps[cell] / 15
        face = np.where((side == 1) & (away < 0), BOTTOM, SIDES[side])
        shade = np.where(self.glows[kind], 1.0, face * np.minimum(light, 1))
        return mix(self.colour[kind] * shade[:, None], HORIZON, np.clip((far - 20) / 80, 0, 0.8))
