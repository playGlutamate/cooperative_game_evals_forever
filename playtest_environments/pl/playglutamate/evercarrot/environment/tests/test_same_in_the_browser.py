"""`web/field.js` and `evercarrot/field.py` must give the same carrot, number for number."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from evercarrot import field as world
from evercarrot.env import MOUTH, trained

SCRIPT = """
import { readFileSync } from "node:fs";
const f = await import(process.argv[1]);
const { nets, seeds, steps, bitten, x, y, radius } = JSON.parse(readFileSync(0, "utf-8"));
const all = nets.map((whole, n) => {
  let field = f.oneCell();
  const rule = f.net(whole), seen = [];
  for (let step = 0; step < steps; step++) {
    if (step === bitten) field = f.bite(field, x, y, radius);
    field = f.grow(field, rule, seeds[n], step);
    if (step % 10 === 9) seen.push(Array.from(field, (v) => v + 0));
  }
  return seen;
});
process.stdout.write(JSON.stringify(all));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_browser_grows_the_same_carrot_to_the_last_number():
    dice = np.random.default_rng(1)
    rules = [trained(), *(world.net(dice.normal(0, spread, world.NUMBERS)) for spread in (0.05, 0.3, 4))]
    seeds = [0, 7, 2**31 + 5, 2**32 - 1]
    given = {
        "nets": [np.concatenate([part.ravel() for part in rule]).tolist() for rule in rules],
        "seeds": seeds, "steps": 60, "bitten": 40, "x": 13, "y": 10, "radius": MOUTH,
    }  # fmt: skip
    page = Path(world.__file__).parent.parent / "web" / "field.js"
    done = subprocess.run(
        ["node", "--input-type=module", "-e", SCRIPT, page.as_uri()],
        input=json.dumps(given), capture_output=True, text=True, encoding="utf-8", timeout=120, check=True,
    )  # fmt: skip
    for rule, seed, seen in zip(rules, seeds, json.loads(done.stdout), strict=True):
        field = world.one_cell()
        for step in range(60):
            if step == 40:
                field = world.bite(field, 13, 10, MOUTH)
            field = world.grow(field, rule, seed, step)
            if step % 10 == 9:
                assert np.array_equal(field.ravel(), seen[step // 10])
    assert np.abs(field).max() == world.LIMIT  # the wildest net runs against the wall, and still agrees
