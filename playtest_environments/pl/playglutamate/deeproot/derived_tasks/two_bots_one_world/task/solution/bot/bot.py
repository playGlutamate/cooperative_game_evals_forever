"""The reference pair: both run this file. `alone.py` is the bot that the workspace came with."""

import json
from pathlib import Path

from pair import Agreeing


class Bot(Agreeing):
    def __init__(self) -> None:
        super().__init__(json.loads(Path(__file__).with_name("together.json").read_text(encoding="utf-8")))
