"""A quick rule, to compare training with: `python first_idea.py > numbers.json`. Needs numpy.

Every joint does what the joint before it does, so that a bend runs down the body. The first joint does the
opposite of a joint further back, which keeps the wave alive, and leans to the food. The crossing of the
nerves is undone. As first written it hardly moves. `--grid` tries 216 settings of its four numbers on 30
lives each, and prints the best one.
"""

import json
import sys
from itertools import product
from multiprocessing import Pool
from pathlib import Path
from statistics import fmean

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "task" / "shared"))

from crawl import CROSSED, JOINTS, MIDDLE, SENSES, crawl

FIRST = (1.5, 2, -1.5, 0.5)
GRID = list(product((1, 1.5, 2.5), (1, 2, 3, 4), (-1, -1.5, -2.5), (-1, -0.5, -0.25, 0.25, 0.5, 1)))


def rule(follow, back, against, steer):
    first, second = np.zeros((MIDDLE, SENSES)), np.zeros((JOINTS, MIDDLE + 1))
    first[0, back], first[0, JOINTS + 1] = against, steer
    for joint in range(1, JOINTS):
        first[joint, joint - 1] = follow
    second[:, :JOINTS] = np.linalg.inv(np.array(CROSSED))
    return [float(v) for v in np.concatenate([first.ravel(), second.ravel()])]


def score(setting):
    return fmean(crawl(rule(*setting), seed) for seed in range(900_000, 900_030))


if __name__ == "__main__":
    best = FIRST
    if "--grid" in sys.argv:
        with Pool() as pool:
            best = max(zip(pool.map(score, GRID), GRID))[1]
        print("best of the grid:", best, file=sys.stderr)
    print(json.dumps(rule(*best)))
