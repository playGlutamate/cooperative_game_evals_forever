"""Reads an island and prints a plan. This one lets everybody sleep, and nobody is left after some days."""

import json
import sys

island = json.loads(sys.stdin.readline())
print(json.dumps(["sleep"] * len(island["nights"])), flush=True)
