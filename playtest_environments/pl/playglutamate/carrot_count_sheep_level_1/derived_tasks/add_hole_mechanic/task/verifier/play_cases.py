"""Runs submitted code. Lives in the jail and knows no expected answers.

Reads one JSON list of cases from stdin and answers each with one line of JSON: [case number, result].
"""

from __future__ import annotations

import base64
import io
import json
import os
import sys
from pathlib import Path

ANSWERS = os.dup(1)
os.dup2(2, 1)  # Anything the submission prints goes to stderr.

from carrot_count_sheep.env import CarrotCountSheepEnv  # noqa: E402

from interfaces.environment import Action  # noqa: E402
from interfaces.serialization import JsonObject, JsonValue  # noqa: E402


def run(case: JsonObject) -> JsonValue:
    if case["op"] == "parse":
        try:
            CarrotCountSheepEnv(Path(case["level"]))
        except ValueError:
            return "ValueError"
        return "ok"
    env = CarrotCountSheepEnv(Path(case["level"])) if "level" in case else CarrotCountSheepEnv()
    env.reset()
    if "state" in case:
        env.load_state(case["state"])
    if case["op"] == "render":
        from PIL import Image

        with Image.open(io.BytesIO(env.render_png())) as image:
            pixels = image.convert("RGB").tobytes()
            return [list(image.size), base64.b64encode(pixels).decode()]
    first = env.state()
    steps = []
    for name, player in case["actions"]:
        result = env.step(Action(name, player))
        steps.append([env.view(), result.changed, result.status])
    return [first, steps, env.state()]


for number, case in enumerate(json.load(sys.stdin)):
    try:
        answer = run(case)
    except Exception as error:  # noqa: BLE001 - submitted code can raise anything
        answer = {"error": f"{type(error).__name__}: {error}"[:200]}
    os.write(ANSWERS, json.dumps([number, answer]).encode() + b"\n")
