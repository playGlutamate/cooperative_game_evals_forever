"""view.js says exactly what view.py says, for every frame's state of two whole battles."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BROWSER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BROWSER.parent / "environment"))

from dendrology_battle import view  # noqa: E402
from dendrology_battle.__main__ import parse_moves  # noqa: E402
from dendrology_battle.emulator import library_path  # noqa: E402
from dendrology_battle.env import DendrologyBattle  # noqa: E402

COMPARE = """
import { readFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";
import { gameView } from "./view.mjs";
const cases = JSON.parse(readFileSync("cases.json"));
const wrong = cases.filter(([hex, expected]) => {
  return !isDeepStrictEqual(gameView(new Uint8Array(Buffer.from(hex, "hex"))), expected);
});
console.log(JSON.stringify({ cases: cases.length, wrong: wrong.slice(0, 3) }));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
@pytest.mark.skipif(not library_path().is_file(), reason="needs the emulator library")
def test_the_page_describes_every_state_as_python_does(tmp_path):
    cases = {}
    for versus, moves in (
        (False, "LRAUDLRSBBLA" + "BRADDA" * 4 + "BRAA" * 60),
        (True, "AA12AS5A45LA3" + "AA1" * 100),
    ):
        game = DendrologyBattle(versus=versus)

        def record(emulator, game=game):
            block = game._cartridge.block()
            cases[block.hex()] = view.game_view(block)

        game.on_frame = record
        game.reset()
        for action in parse_moves(moves):
            game.step(action)
    assert {case["status"] for case in cases.values()} > {"playing"}
    shutil.copy(BROWSER / "view.js", tmp_path / "view.mjs")
    (tmp_path / "cases.json").write_text(json.dumps(list(cases.items())), encoding="utf-8")
    (tmp_path / "compare.mjs").write_text(COMPARE, encoding="utf-8")
    result = subprocess.run(
        ["node", "compare.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True, timeout=60
    )
    assert json.loads(result.stdout) == {"cases": len(cases), "wrong": []}
    assert len(cases) > 100
