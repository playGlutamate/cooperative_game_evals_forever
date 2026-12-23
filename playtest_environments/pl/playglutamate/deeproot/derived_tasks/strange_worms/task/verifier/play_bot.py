"""Runs a submitted learner. Lives in the jail: one question in on each line, one answer out on each line."""

from __future__ import annotations

import json
import os
import sys

ACTIONS = os.dup(1)
os.dup2(2, 1)  # Anything the bot prints goes to stderr, and nobody reads more than its end.
sys.path.insert(0, os.getcwd())

from learner import Learner  # noqa: E402

bot = Learner()
for line in sys.stdin:
    action = bot.act(json.loads(line))
    try:
        text = json.dumps(action)
    except (TypeError, ValueError, RecursionError):
        text = "null"
    data = text.encode() + b"\n"
    while data:
        data = data[os.write(ACTIONS, data) :]
