"""The battle in a browser is the same battle: every picture, every sound and every word about it.

The first test needs what `build.sh` makes. Build it, and set DENDROLOGY_BROWSER to its folder.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from dendrology_battle import view
from dendrology_battle.__main__ import parse_moves
from dendrology_battle.emulator import Emulator, library_path
from dendrology_battle.env import DendrologyBattle

BROWSER = Path(__file__).resolve().parent.parent
ENVIRONMENT = BROWSER.parent / "environment"
BUILT = os.environ.get("DENDROLOGY_BROWSER", "")
RECORDED = json.loads((ENVIRONMENT / "tests" / "same_everywhere.json").read_text("utf-8"))
# Those of environment/tests/test_same_everywhere.py.
BATTLES = {
    "solo": (False, "LRAUDLRSBBLA" + "BRADDA" * 4 + "BRAA" * 60),
    "versus": (True, "AA12AS5A45LA3" + "AA1" * 100),
}
# Whoever asks for the comparison, and CI, gets a failure when something is missing, never a skipped test.
MUST_RUN = bool(BUILT or os.environ.get("CI"))
pytestmark = [
    pytest.mark.skipif(not MUST_RUN and shutil.which("node") is None, reason="needs Node.js"),
    pytest.mark.skipif(not MUST_RUN and not library_path().is_file(), reason="build the emulator first"),
]

REPLAY = """
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
const [folder, trace] = process.argv.slice(2);
const load = (name) => import(pathToFileURL(`${folder}/${name}`));
const { default: createHost } = await load("gba_host.mjs");
const { Machine } = await load("machine.js");
const host = await createHost({ wasmBinary: readFileSync(`${folder}/gba_host.wasm`) });
const machine = new Machine(host, readFileSync(`${folder}/dendrology_battle.gba`));
const hash = createHash("sha256");
let keys = 0;
let frames = 0;
for (const [what, ...values] of JSON.parse(readFileSync(trace))) {
  if (what === "reset") host._gba_reset(machine.handle);
  else if (what === "write") machine.write(...values);
  else if (what === "keys") [keys] = values;
  else if (what === "run") machine.run(keys);
  else {
    hash.update(machine.picture()).update(machine.sound());
    frames++;
  }
}
console.log(JSON.stringify({ frames, pictures_and_sound: hash.digest("hex") }));
"""

COMPARE = """
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { isDeepStrictEqual } from "node:util";
const [script, file] = process.argv.slice(2);
const { gameView } = await import(pathToFileURL(script));
const cases = JSON.parse(readFileSync(file));
const wrong = cases.filter(([hex, expected]) => {
  return !isDeepStrictEqual(gameView(new Uint8Array(Buffer.from(hex, "hex"))), expected);
});
console.log(JSON.stringify({ cases: cases.length, wrong: wrong.slice(0, 3) }));
"""


def play(name, on_frame):
    versus, moves = BATTLES[name]
    game = DendrologyBattle(versus=versus)
    game.on_frame = on_frame
    game.reset()
    for action in parse_moves(moves):
        game.step(action)
    assert game.status().value != "playing"


def node(folder, script, *arguments):
    file = folder / "script.mjs"
    file.write_text(script, encoding="utf-8")
    command = ["node", str(file), *map(str, arguments)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


@pytest.mark.skipif(not BUILT, reason="set DENDROLOGY_BROWSER to a folder that browser/build.sh made")
@pytest.mark.parametrize("name", BATTLES)
def test_every_frame_in_the_browser_is_as_recorded(name, tmp_path, monkeypatch):
    trace = []

    def write_down(method, entries):
        original = getattr(Emulator, method)

        def both(self, *values, **options):
            trace.extend(entries(*values))
            return original(self, *values, **options)

        monkeypatch.setattr(Emulator, method, both)

    write_down("reset", lambda: [["reset"]])
    write_down("set_keys", lambda keys: [["keys", int(keys)]])
    write_down("write", lambda address, data: [["write", address, list(data)]])
    write_down("run", lambda frames=1: [["run"]] * frames)
    play(name, lambda emulator: trace.append(["hash"]))
    (tmp_path / "trace.json").write_text(json.dumps(trace), encoding="utf-8")
    recorded = {key: RECORDED[name][key] for key in ("frames", "pictures_and_sound")}
    assert node(tmp_path, REPLAY, Path(BUILT).resolve(), tmp_path / "trace.json") == recorded


def test_the_page_says_what_python_says(tmp_path):
    cases = {}

    def record(emulator):
        block = emulator.read(0x0200_0000, 0x107)
        cases[block.hex()] = view.game_view(block)

    for name in BATTLES:
        play(name, record)
    assert len(cases) > 100
    (tmp_path / "cases.json").write_text(json.dumps(list(cases.items())), encoding="utf-8")
    result = node(tmp_path, COMPARE, BROWSER / "view.js", tmp_path / "cases.json")
    assert result == {"cases": len(cases), "wrong": []}
