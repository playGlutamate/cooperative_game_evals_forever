"""The five faults of the broken bot. Run this file to write it again after the reference bot has changed."""

from __future__ import annotations

from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "reference_bot" / "bot.py"
BROKEN = HERE / "task" / "workspace" / "bot" / "bot.py"

# Name, the correct code, the faulty code.
BUGS: tuple[tuple[str, str, str], ...] = (
    # It asks for an item that does not exist, and waits forever without its last piece of armour.
    ("boots", '("iron_boots", 4)', '("iron_boot", 4)'),
    # Near the western edge of the world the view is cut short, and everything lands in the wrong place.
    (
        "edge",
        '(x0, y0, z0), (wide, high, deep) = view["origin"], view["size"]\n',
        '(_, y0, z0), (wide, high, deep) = view["origin"], view["size"]\n'
        '        x0 = self.o["pos"][0] - wide // 2\n',
    ),
    # It worries about the furthest enemy, and ignores the one that is biting.
    ("furthest", "near.sort(key=lambda n: n[0])", "near.sort(key=lambda n: -n[0])"),
    # Two features of the fight have changed places, so the learned weights mean something else.
    (
        "features",
        "            min(near, 6) / 6,\n            float(near <= 1),\n",
        "            float(near <= 1),\n            min(near, 6) / 6,\n",
    ),
    # Back at the sapling it stops three blocks away, and thinks that this is too far to plant the heartseed.
    ("home", "if x * x + z * z + (y - 1) ** 2 <= 16:", "if x * x + z * z + (y - 1) ** 2 <= 2:"),
)


def break_it(source: str, names: tuple[str, ...] = tuple(name for name, _, _ in BUGS)) -> str:
    for name, good, bad in BUGS:
        if name not in names:
            continue
        if source.count(good) != 1:
            raise ValueError(f"the place for the fault {name!r} is not there exactly once")
        source = source.replace(good, bad)
    return source


if __name__ == "__main__":
    BROKEN.write_text(break_it(REFERENCE.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"wrote {BROKEN}")
