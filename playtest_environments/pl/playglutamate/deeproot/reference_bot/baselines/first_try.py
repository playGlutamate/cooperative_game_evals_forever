# ruff: noqa
"""A first try at `build_the_bot`, without training: remembers what it saw, finds paths that may dig, and has a list of goals.

An agent wrote it from GAME.md and the engine, in three versions, while testing the task. It had read the task's README and grader
before, but not the reference bot. This is the third version, laid out anew by the formatter and otherwise untouched.
"""

import heapq
from math import ceil

X, Y, Z = 64, 48, 64
L = X * Z
HARD = {
    "s": (8, "p", 1),
    "d": (2, "", 0),
    "g": (2, "", 0),
    "a": (2, "", 0),
    "L": (6, "a", 0),
    "P": (6, "a", 0),
    "l": (1, "", 0),
    "p": (1, "", 0),
    "k": (4, "a", 0),
    "W": (4, "a", 0),
    "F": (8, "p", 1),
    "c": (9, "p", 1),
    "i": (12, "p", 2),
    "D": (20, "p", 3),
    "r": (10, "p", 1),
    "m": (3, "", 0),
    "b": (1, "", 0),
    "u": (1, "", 0),
    "n": (2, "", 0),
    "x": (2, "", 0),
    "G": (30, "p", 3),
    "B": (1, "", 0),
}
OPEN = set(".~to'fve")
DIRS = (("north", 0, -1), ("south", 0, 1), ("east", 1, 0), ("west", -1, 0))
PICK = (("iron_pick", 3, 5), ("stone_pick", 2, 3), ("wood_pick", 1, 2))
AXE = (("stone_axe", 2, 3), ("wood_axe", 1, 2))


def near(a, b):
    return max(abs(a[0] - b[0]), abs(a[2] - b[2]))


class Bot:
    def __init__(s):
        s.m = ["?"] * (L * Y)
        s.path = []
        s.key = None
        s.lifted = set()
        s.done = set()
        s.seen = {}
        s.way = 0
        s.ready = 0
        s.stuck = 0
        s.last = None
        s.ban = {}
        s.spots = {c: set() for c in "LPicbG"}
        s.log = ""
        s.count = 0

    def at(s, x, y, z):
        return s.m[x + X * (z + Z * y)] if 0 <= x < X and 0 <= y < Y and 0 <= z < Z else "X"

    def learn(s, o):
        b = o["blocks"]
        x0, y0, z0 = b["origin"]
        w, h, d = b["size"]
        c = b["cells"]
        k = 0
        for y in range(y0, y0 + h):
            for z in range(z0, z0 + d):
                i = x0 + X * (z + Z * y)
                new = c[k : k + w]
                if s.m[i : i + w] != list(new):
                    old = s.m[i : i + w]
                    s.m[i : i + w] = new
                    for n, (p, q) in enumerate(zip(old, new)):
                        if p != q:
                            if p in s.spots:
                                s.spots[p].discard((x0 + n, y, z))
                            if q in s.spots:
                                s.spots[q].add((x0 + n, y, z))
                k += w

    def digtime(s, c):
        if c in OPEN:
            return 0
        if c == "?":
            return 4
        if c not in HARD:
            return None
        h, t, tier = HARD[c]
        sp = 1
        got = 0
        for n, ti, v in PICK if t == "p" else AXE if t == "a" else ():
            if n in s.inv:
                sp, got = v, ti
                break
        return None if got < tier else ceil(h / sp)

    def solid(s, x, y, z):
        return s.at(x, y, z) not in OPEN

    def edges(s, p):
        x, y, z = p
        blocks = s.inv.get("dirt", 0) + s.inv.get("stone", 0)
        dt = lambda *c: s.digtime(s.at(*c))
        grounded = p in s.lifted or s.solid(x, y - 1, z) or s.at(x, y, z) == "~"
        for n, dx, dz in DIRS:
            a, c = x + dx, z + dz
            if not (0 < a < X - 1 and 0 < c < Z - 1):
                continue
            foot = s.at(a, y, c)
            t1, t2 = dt(a, y, c), dt(a, y + 1, c)
            if t1 is not None and t2 is not None and foot != "e":
                f = y
                while y - f <= s.drop and not s.solid(a, f - 1, c) and s.at(a, f, c) != "~":
                    f -= 1
                if s.at(a, f, c) != "e" and y - f <= s.drop:
                    yield (
                        (a, f, c),
                        1 + t1 + t2 + (y - f) * 0.5 + (3 if foot == "~" else 0) + (max(0, y - f - 3) * 12),
                        [(a, y + 1, c), (a, y, c)],
                        ("move", n),
                    )
                elif blocks > 3 and grounded and s.at(a, y - 1, c) in ".~e":
                    yield (a, y, c), 3 + t1 + t2, [(a, y + 1, c), (a, y, c)], ("bridge", n, (a, y - 1, c))
            if grounded and s.solid(a, y, c) and s.at(a, y, c) != "?":
                t = [dt(x, y + 2, z), dt(a, y + 2, c), dt(a, y + 1, c)]
                if None not in t:
                    yield (
                        (a, y + 1, c),
                        1.2 + sum(t),
                        [(x, y + 2, z), (a, y + 2, c), (a, y + 1, c)],
                        ("move", n),
                    )
        t = dt(x, y - 1, z)
        if t is not None and y > 2:
            f = y - 1
            while y - f <= s.drop + 1 and not s.solid(x, f - 1, z) and s.at(x, f, z) != "~":
                f -= 1
            if y - f <= s.drop + 1 and s.at(x, f, z) != "e":
                yield (x, f, z), 1 + t + max(0, y - f - 3) * 12, [(x, y - 1, z)], ("wait",)
        t = dt(x, y + 2, z)
        if t is not None and blocks > 0 and grounded and s.at(x, y, z) in ".~'fv":
            yield (x, y + 1, z), 2 + t, [(x, y + 2, z)], ("pillar",)

    def plan(s, start, goal, h, limit=9000):
        s.lifted = set()
        best = {start: 0}
        prev = {}
        q = [(h(start), 0, start)]
        n = 0
        while q:
            _, g, p = heapq.heappop(q)
            if g > best[p]:
                continue
            if goal(p):
                out = []
                while p != start:
                    q0, clr, a = prev[p]
                    out.append((p, clr, a))
                    p = q0
                return out[::-1]
            n += 1
            if n > limit:
                return None
            for r, c, clr, a in s.edges(p):
                if r in s.ban and s.ban[r] > s.step:
                    continue
                k = g + c
                if a[0] in ("pillar", "bridge"):
                    s.lifted.add(r)
                if k < best.get(r, 1e9):
                    best[r] = k
                    prev[r] = (p, clr, a)
                    heapq.heappush(q, (k + h(r), k, r))
        return None

    def go(s, key, goal, h, limit=9000):
        """One action towards the goal, or None if there or no way."""
        if key != s.key or not s.path or s.path[0][3] != s.pos:
            if key == s.key and len(s.path) > 1 and s.path[0][0] == s.pos:
                s.path.pop(0)
                s.path[0] = (*s.path[0][:3], s.pos)
            else:
                p = s.plan(s.pos, goal, h, limit)
                s.key = key
                s.count = 0
                if not p:
                    s.path = []
                    s.fail = p is None
                    return None
                s.path = [(*e, None) for e in p]
                s.path[0] = (*s.path[0][:3], s.pos)
        s.count += 1
        if s.count > 400:
            s.path = []
            s.key = None
            s.count = 0
        if not s.path:
            return None
        r, clr, a, _ = s.path[0]
        if s.stuck > 25:
            s.ban[r] = s.step + 150
            s.path = []
            s.stuck = 0
            return {"name": "wait"}
        for c in clr:
            if s.solid(*c):
                if s.digtime(s.at(*c)) is None:
                    s.path = []
                    return {"name": "wait"}
                return {"name": "mine", "args": {"at": list(c)}}
        if a[0] == "move":
            return {"name": "move", "args": {"dir": a[1]}}
        if a[0] == "bridge":
            if not s.solid(*a[2]):
                return {"name": "place", "args": {"at": list(a[2]), "block": s.filler()}}
            return {"name": "move", "args": {"dir": a[1]}}
        if a[0] == "pillar":
            return {"name": "place", "args": {"at": list(s.pos), "block": s.filler()}}
        return {"name": "wait"}

    def filler(s):
        return "dirt" if s.inv.get("dirt") else "stone"

    def exposed(s, x, y, z):
        return any(
            not s.solid(x + a, y + b, z + c)
            for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))
        )

    def reach(s, c, far=20):
        x, y, z = s.pos
        return (c[0] - x) ** 2 + (c[1] - y - 1) ** 2 + (c[2] - z) ** 2 <= far

    def fetch(s, letters, exploring, low=0):
        """Mine the nearest of these blocks, or look for one."""
        x, y, z = s.pos
        found = []
        if letters == "s":
            found = [
                (a, b, c)
                for b in range(max(0, y - 6), y + 5)
                for c in range(z - 5, z + 6)
                for a in range(x - 5, x + 6)
                if s.at(a, b, c) == "s"
            ]
        else:
            found = [f for l in letters for f in s.spots[l]]
        found = [f for f in found if s.ban.get(f, 0) <= s.step]
        for f in sorted(found, key=lambda f: abs(f[0] - x) + abs(f[1] - y) + abs(f[2] - z))[:12]:
            if s.reach(f) and s.exposed(*f) and s.digtime(s.at(*f)) is not None:
                return {"name": "mine", "args": {"at": list(f)}}
        if found:
            t = min(found, key=lambda f: abs(f[0] - x) + 2 * abs(f[1] - y) + abs(f[2] - z))
            if s.key and s.key[0] == "get" and s.at(*s.key[1]) in letters:
                t = s.key[1]
            a = s.go(
                ("get", t),
                lambda p: abs(p[0] - t[0]) + abs(p[2] - t[2]) <= 1 and -2 <= t[1] - p[1] <= 3 or p == t,
                lambda p: abs(p[0] - t[0]) + abs(p[2] - t[2]) + abs(p[1] - t[1]) - 3,
            )
            if a:
                return a
            if abs(x - t[0]) + abs(z - t[2]) <= 1 and -2 <= t[1] - y <= 3:
                # there, but it is buried: dig towards it
                for c in (
                    (t[0], y + 1, t[2]),
                    (t[0], y, t[2]),
                    (x, y + 2, z),
                    (t[0], y + 2, t[2]),
                    (x, y - 1, z),
                ):
                    if s.solid(*c) and s.digtime(s.at(*c)):
                        return {"name": "mine", "args": {"at": list(c)}}
            s.ban[t] = s.step + 400
        return exploring()

    def tour(s, points, tag, r=4):
        """The nearest of these places that was not visited yet."""
        for _ in range(3):
            left = [k for k in range(len(points)) if (tag, k) not in s.done]
            if not left:
                s.done = {d for d in s.done if d[0] != tag}
                left = list(range(len(points)))
            f = lambda p, t: near(p, t) + (0 if t[1] is None else abs(p[1] - t[1]))
            k = (
                s.key[1]
                if s.key and s.key[0] == tag and s.key[1] in left
                else min(left, key=lambda k: f(s.pos, points[k]))
            )
            t = points[k]
            ok = lambda p: near(p, t) <= r and (t[1] is None or abs(p[1] - t[1]) <= 2)
            if ok(s.pos):
                s.done.add((tag, k))
                s.key = None
                continue
            a = s.go((tag, k), ok, lambda p: (3 if tag != "surface" else 1.2) * f(p, t), 5000)
            if a:
                return a
            s.done.add((tag, k))
            s.key = None
        return {"name": "move", "args": {"dir": DIRS[s.step // 9 % 4][0]}}

    def surface(s):
        return s.tour(
            [
                (32 + dx, None, 32 + dz)
                for dx, dz in (
                    (10, 10),
                    (-10, 10),
                    (-10, -10),
                    (10, -10),
                    (22, 0),
                    (0, 22),
                    (-22, 0),
                    (0, -22),
                    (24, 24),
                    (-24, 24),
                    (-24, -24),
                    (24, -24),
                )
            ],
            "surface",
        )

    def mines(s):
        return s.tour(
            [
                (x, 20, z)
                for x, z in (
                    (32, 42),
                    (46, 46),
                    (54, 32),
                    (46, 16),
                    (32, 10),
                    (16, 16),
                    (9, 32),
                    (16, 46),
                    (16, 56),
                    (32, 56),
                    (56, 56),
                    (56, 10),
                    (8, 8),
                )
            ],
            "mines",
            3,
        )

    def craft(s, item):
        return {"name": "craft", "args": {"item": item}}

    def station(s, kind):
        """Stand near a workbench or furnace, placing the carried one."""
        l = "W" if kind == "workbench" else "F"
        x, y, z = s.pos
        for b in range(max(0, y - 2), y + 4):
            for c in range(z - 4, z + 5):
                for a in range(x - 4, x + 5):
                    if s.at(a, b, c) == l:
                        return None
        if kind in s.inv:
            for n, dx, dz in DIRS:
                for dy in (0, 1):
                    c = (x + dx, y + dy, z + dz)
                    if s.at(*c) in ".~'fv" and s.solid(x + dx, y + dy - 1, z + dz):
                        return {"name": "place", "args": {"at": list(c), "block": kind}}
            for n, dx, dz in DIRS:
                if s.digtime(s.at(x + dx, y + 1, z + dz)):
                    return {"name": "mine", "args": {"at": [x + dx, y + 1, z + dz]}}
        return s.craft(kind) if kind == "workbench" else s.station("workbench") or s.craft(kind)

    def act(s, o):
        s.inv = o["inventory"]
        s.pos = tuple(o["pos"])
        s.step = o["step"]
        s.hp, s.food = o["health"], o["food"]
        s.o = o
        s.learn(o)
        s.drop = 3 if s.hp < 14 else 5
        a = s.decide(o)
        k = (s.pos, str(a), len(s.inv), sum(s.inv.values()))
        s.stuck = s.stuck + 1 if s.last and s.last[0] == s.pos else 0
        if s.stuck > 60:
            s.stuck = 0
            s.path = []
            s.key = None
            a = {"name": "move", "args": {"dir": DIRS[s.step % 4][0]}}
        s.last = k
        return a

    def decide(s, o):
        inv = s.inv
        has = lambda n, k=1: inv.get(n, 0) >= k
        ms = o["milestones"]
        x, y, z = s.pos
        # --- stay alive
        eat = next((f for f in ("cooked_meat", "berry", "glowcap", "meat") if f in inv), None)
        if eat and (s.food <= 12 or s.hp < 12 and s.food < 17):
            return {"name": "eat", "args": {"item": eat}}
        boss = [m for m in o["mobs"] if m["kind"].startswith("gnaw")]
        foes = [m for m in o["mobs"] if m["kind"] in ("husk", "rootling")]

        def d2(m):
            return (
                (m["pos"][0] - x) ** 2
                + (m["pos"][2] - z) ** 2
                + min(abs(m["pos"][1] + u - y - 1) for u in ((0, 1) if m["kind"] == "husk" else (0,))) ** 2
            )

        foes = [m for m in foes if d2(m) <= 7]
        if foes and not (boss and boss[0]["act"] == "stunned"):
            if s.step >= s.ready:
                s.ready = s.step + 3
                return {"name": "attack", "args": {"id": min(foes, key=d2)["id"]}}
            if s.path is not None and not boss:
                return {"name": "wait"}
        if boss:
            return s.fight(boss, d2)
        # --- the end
        sx, sy, sz = o["sapling"]
        if has("heartseed"):
            if s.reach((sx, sy, sz)):
                return {"name": "plant"}
            return s.go(
                ("home",),
                lambda p: abs(p[0] - sx) + abs(p[2] - sz) <= 2 and abs(p[1] - sy) <= 1,
                lambda p: 1.5 * (abs(p[0] - sx) + abs(p[2] - sz)) + 5 * max(0, sy - p[1]),
                20000,
            ) or {"name": "wait"}
        # --- meat that walks by
        if s.need_food(o):
            for m in sorted((m for m in o["mobs"] if m["kind"] == "puffling"), key=d2)[:1]:
                if d2(m) <= 7:
                    if s.step >= s.ready:
                        s.ready = s.step + 3
                        return {"name": "attack", "args": {"id": m["id"]}}
                    return {"name": "wait"}
                if d2(m) <= 200 and abs(m["pos"][1] - y) < 5:
                    t = tuple(m["pos"])
                    a = s.go(
                        ("meat", m["id"], s.step // 6),
                        lambda p: near(p, t) <= 1 and abs(p[1] - t[1]) <= 1,
                        lambda p: near(p, t),
                        2500,
                    )
                    if a:
                        return a
        worn = o["worn"]
        planks = inv.get("plank", 0)
        # --- wood and the first tools
        if not worn and not any(n in inv for n in ("stone_pick", "iron_pick")):
            if has("log") and (planks < 12):
                return s.craft("plank")
            if "wood_pick" not in inv:
                if planks + 4 * inv.get("log", 0) < (14 if not (has("workbench") or s.benched()) else 8):
                    return s.fetch("LP", s.surface)
                return s.station("workbench") or s.craft("wood_pick")
            if not has("stone", 7):
                return s.fetch("s", s.down)
            if planks < 3:
                return s.fetch("LP", s.surface)
            return s.station("workbench") or s.craft("stone_pick")
        if "stone_sword" not in inv and "iron_sword" not in inv and has("stone", 3) and planks >= 1:
            return s.station("workbench") or s.craft("stone_sword")
        total = inv.get("log", 0) * 4 + planks
        if not worn and "iron_pick" not in inv and total < 22 and s.step < 900:
            return s.fetch("LP", s.surface)
        if has("log") and planks < 8:
            return s.craft("plank")
        # --- food for the way
        if s.need_food(o) and s.step < 300:
            return s.fetch("b", s.surface)
        # --- iron
        items = [n for n in ("iron_pick", "iron_sword") if n not in inv] + [
            n for n in ("iron_plate", "iron_helm", "iron_boots") if n not in worn
        ]
        cost = {"iron_pick": 4, "iron_sword": 4, "iron_helm": 5, "iron_plate": 7, "iron_boots": 4}
        want = sum(cost[n] for n in items)
        if items:
            ore, ing, coal = inv.get("iron_ore", 0), inv.get("ingot", 0), inv.get("coal", 0)
            raw = inv.get("meat", 0)
            if ore + ing >= want or s.smelting:
                s.smelting = ore > 0 or ing > 0
                if ore and coal:
                    return (
                        s.station("furnace") or s.craft("ingot")
                        if has("furnace") or s.furnaced() or has("stone", 10)
                        else s.fetch("s", s.down)
                    )
                if ore:
                    return s.fetch("c", s.mines)
                if raw and planks > 6 and s.furnaced():
                    return s.craft("cooked_meat")
                for n in items:
                    if ing >= cost[n]:
                        if planks < 2 and n in ("iron_pick", "iron_sword"):
                            return s.fetch("LP", s.surface)
                        return s.station("workbench") or s.craft(n)
                s.smelting = False
            if ore + ing < want:
                return s.fetch("i" if coal + ing >= want else "ic", s.mines)
            return s.fetch("c", s.mines)
        if not has("workbench"):
            pass
        # --- the Rootworld
        if inv.get("stone", 0) + inv.get("dirt", 0) < 40:
            return s.fetch("s", s.down)
        if o["galls_left"]:
            return s.fetch("G", s.root)
        return s.tour([(32, 5, 32), (20, 5, 20), (44, 5, 44)], "worm")

    smelting = False

    def furnaced(s):
        return s.close("F")

    def benched(s):
        return s.close("W")

    def close(s, l):
        x, y, z = s.pos
        return any(
            s.at(a, b, c) == l
            for b in range(max(0, y - 2), y + 4)
            for c in range(z - 4, z + 5)
            for a in range(x - 4, x + 5)
        )

    def need_food(s, o):
        i = s.inv
        return (
            i.get("meat", 0) * 8 + i.get("cooked_meat", 0) * 8 + i.get("berry", 0) * 2 + s.food < 60
            and s.pos[1] > 24
        )

    def down(s):
        return s.tour(
            [(s.pos[0] // 8 * 8 + 4, 20, s.pos[2] // 8 * 8 + 4)],
            "down%d" % (s.pos[0] // 8 * 8 + s.pos[2] // 8),
            2,
        )

    def root(s):
        return s.tour(
            [
                (x, 6, z)
                for x, z in (
                    (16, 16),
                    (8, 8),
                    (24, 8),
                    (24, 24),
                    (8, 24),
                    (16, 48),
                    (8, 40),
                    (24, 40),
                    (24, 56),
                    (8, 56),
                    (48, 48),
                    (40, 40),
                    (56, 40),
                    (56, 56),
                    (40, 56),
                    (48, 16),
                    (40, 8),
                    (56, 8),
                    (56, 24),
                    (40, 24),
                )
            ],
            "root",
            4,
        )

    def fight(s, boss, d2):
        head = next((m for m in boss if m["kind"] == "gnaw"), None)
        x, y, z = s.pos
        if not head:
            return {"name": "wait"}
        hx, hy, hz = head["pos"]
        if head["act"] in ("stunned", "hurt") or d2(head) <= 5 and s.step >= s.ready:
            if d2(head) <= 7:
                if s.step >= s.ready:
                    s.ready = s.step + 3
                    return {"name": "attack", "args": {"id": head["id"]}}
                return {"name": "wait"}
            a = s.go(
                ("head", s.step // 4),
                lambda p: (p[0] - hx) ** 2 + (p[2] - hz) ** 2 + (p[1] + 1 - hy) ** 2 <= 6,
                lambda p: max(0, abs(p[0] - hx) + abs(p[2] - hz) - 2),
                2500,
            )
            if a:
                return a
        best = None
        for r, c, clr, a in s.edges(s.pos):
            if a[0] != "move" or c > 3:
                continue
            gap = min(
                abs(m["pos"][0] - r[0]) + abs(m["pos"][2] - r[2]) + max(0, abs(m["pos"][1] - r[1]) - 1)
                for m in boss
            )
            v = min(gap, 6) - c * 0.1
            if head["act"] == "charge":
                v += min(4, min(abs(r[0] - hx), abs(r[2] - hz)))
            if s.at(r[0], r[1], r[2]) == "e":
                v -= 50
            if best is None or v > best[0]:
                best = (v, a[1])
        gap = min(abs(m["pos"][0] - x) + abs(m["pos"][2] - z) for m in boss)
        if best and (gap < 5 or head["act"] == "charge"):
            return {"name": "move", "args": {"dir": best[1]}}
        return {"name": "wait"}
