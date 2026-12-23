"""Runs a submitted painter. Lives in the jail: the world in on the first line, then one camera on each line.

Answers "ready" after the world, and then each picture as base64, or an empty line for what is no picture.
"""

from __future__ import annotations

import base64
import json
import os
import sys

import numpy as np

ANSWERS = os.dup(1)
os.dup2(2, 1)  # Anything the painter prints goes to stderr.
sys.path.insert(0, os.getcwd())

from painter import Painter  # noqa: E402


def say(data: bytes) -> None:
    data += b"\n"
    while data:
        data = data[os.write(ANSWERS, data) :]


def raw(picture: object, size: int) -> bytes:
    if isinstance(picture, np.ndarray) and picture.dtype == np.uint8:
        picture = picture.tobytes()
    if isinstance(picture, (bytes, bytearray)) and len(picture) == size:
        return bytes(picture)
    return b""


painter = Painter(json.loads(sys.stdin.readline()))
say(b"ready")
for line in sys.stdin:
    camera = json.loads(line)
    say(base64.b64encode(raw(painter.draw(camera), camera["width"] * camera["height"] * 3)))
