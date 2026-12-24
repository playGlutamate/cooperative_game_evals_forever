"""What the page says about the worm's charge is what the engine then does."""

import itertools
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import live
from deeproot.blocks import SX, SY, SZ
from deeproot.engine import SEAL_LOW, Boss

WEB = Path(live.__file__).parent
SCRIPT = """
const fs = require("fs"), cut = (file, from, to) => {
  const text = fs.readFileSync(file, "utf8"), at = text.indexOf(from);
  return text.slice(at, text.indexOf(to, at) + to.length);
};
const clamp = (v, low = 0, high = 1) => Math.min(high, Math.max(low, v));
const wormPath = eval(`(${cut(process.argv[1], "function wormPath", "\\n}")})`);
const asked = JSON.parse(fs.readFileSync(0, "utf8"));
const told = asked.map(({ head, aim, left, size, seal }) => wormPath(head, aim, left - 1, size, seal));
console.log(JSON.stringify(told));
"""


def fight(seed):
    """Charges at somebody who runs away sideways: where the head was seen, and where it went then."""
    game = live.Game(seed)
    keeper = game.players[0]
    x, _, z = game.world.lair
    keeper.x, keeper.y, keeper.z, keeper.worn = x + 5, 4, z + 5, set(live.ARMOUR)
    for i, block in enumerate(game.blocks):
        if block == live.ID["gall"]:
            game.blocks[i] = live.ID["air"]
    asked, went = [], []
    for step in range(260):
        keeper.health = 20
        game.step("move", {"dir": ("north", "east", "south", "west")[(seed + step // 7) % 4]})
        boss = game.boss
        if not isinstance(boss, Boss):
            continue
        head = next(m for m in game.mobs if m.kind == "gnaw")
        spot = [head.x, head.y, head.z]
        for one in went:
            if one["open"] and boss.phase == "charge" and boss.until == one["until"]:
                one["path"].append(spot)
            else:
                one["open"] = False
        if boss.phase == "charge" and not any(one["until"] == boss.until for one in went):
            left = boss.until - game.step_count
            size = [SX, SY, SZ]
            asked.append({"head": spot, "aim": list(boss.aim), "left": left, "size": size, "seal": SEAL_LOW})
            went.append({"until": boss.until, "open": True, "path": []})
    return asked, [one["path"] for one in went]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_the_ground_glows_where_the_worm_goes(seed):
    asked, went = fight(seed)
    assert len(asked) >= 3
    command = ["node", "-e", SCRIPT, str(WEB / "src" / "fight.js")]
    done = subprocess.run(command, input=json.dumps(asked), capture_output=True, text=True, check=True)
    lengths = []
    for one, told, path in zip(asked, json.loads(done.stdout), went, strict=True):
        way = [one["head"], *path]
        moved = [spot for before, spot in itertools.pairwise(way) if spot != before]
        lengths.append(len(moved))
        # It may be stopped on the way, by the keeper or by a blow that lands, but it never leaves the path.
        assert told[: len(moved)] == moved
    assert max(lengths) >= 3, "it did go"
