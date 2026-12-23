"""The 109 numbers worked out by thinking, to compare training with: `python by_reasoning.py > numbers.json`.

A second author designed this from `crawl.py` alone, without having seen any other worm or score. No
search and no fitting: only a wave, pseudo-inverses and the inverse of CROSSED. It is the best of 25
designs that were scored, and its constants were set by hand after looking at scores and single lives.

Gait. A bend that runs from head to tail pushes the worm forward: joint_j = A sin(wt - K s_j) + standing
bend.
No clock. The joints themselves are the clock: read as a cos(ph) + b sin(ph) + standing bend, (a, b) is a
clock's hand.
Layer 1, seven cells: each looks at the hand from its own direction and saturates, so they know its
angle, not its size.
Layer 1, cell 6: is the food to the left of where the whole body points (the swing of the head is taken
out)?
Layer 2: each nerve is a square wave that runs LEAD ahead of the joints it must move; its phase comes
from CROSSED^-1.
Turning shifts the threshold of the square waves, so that all joints linger on one side while the wave
goes on. The hand is read so that this standing bend does not disturb it, or a turn would stop the clock.
Limp joint. Every cell listens to all joints, so a missing one distorts the clock and does not cut it.
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "task" / "shared"))

from crawl import CROSSED, PIECES

K = 1.0  # wave number, radians per unit of body: about one wave on the body
LEAD = 1.1  # the command runs this far ahead of the joint: more is a faster but smaller wave
CLOCK = 10.0  # how hard-edged the clock cells are
SQUARE = 2.5  # how square the nerves are
BETA = 0.5  # threshold shift for turning
SHARP = 2.0  # how quickly turning saturates with the bearing of the food
PROFILE = [1, 1.2, 1, 1.2, 1]  # the standing bend asked of each joint in a turn


def build():
    L = np.array(PIECES)
    C = np.array(CROSSED)
    un = np.linalg.inv(C)
    s = np.cumsum(L)[:5]
    ph = K * s
    first = np.zeros((8, 8))
    second = np.zeros((5, 9))
    cells = [0, 1, 2, 3, 4, 5, 7]
    lean = un @ PROFILE
    basis = np.array([np.cos(ph), np.sin(ph), C @ lean])
    hand = np.linalg.pinv(basis.T)[:2]  # joints -> (a, b), blind to the standing bend
    look = np.arange(7) * np.pi / 7
    views = np.array([np.cos(look), np.sin(look)])
    first[cells, :5] = CLOCK * views.T @ hand
    c = (L.sum() - s) / L.sum()  # mean direction of the body = facing + sum c_j joint_j
    swing = np.linalg.pinv(basis) @ np.array([c @ np.cos(ph), c @ np.sin(ph), 0])
    first[6, :5] = -SHARP * swing
    first[6, 6] = SHARP
    wave = un @ np.array([np.cos(ph - LEAD), np.sin(ph - LEAD)]).T
    wave /= np.hypot(*wave.T)[:, None]  # every nerve swings fully
    second[:, cells] = SQUARE * wave @ views * (2 / 7)
    second[:, 6] = -SQUARE * BETA * lean  # food on the left -> negative joints
    return first, second


def numbers():
    first, second = build()
    return [float(v) for v in np.concatenate([first.ravel(), second.ravel()])]


if __name__ == "__main__":
    print(json.dumps(numbers()))
