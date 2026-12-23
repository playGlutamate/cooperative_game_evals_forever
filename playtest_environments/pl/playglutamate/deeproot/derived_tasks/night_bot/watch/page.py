"""An attempt at this task: a film of the bot's best game, and the results of all its games."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "environment" / "web"))

from attempt_page import page_of_bots as page_of  # noqa: F401
