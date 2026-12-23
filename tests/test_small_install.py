"""The README starts with a plain `uv sync`, which leaves out everything that only runs models."""

import os
import subprocess
import sys

import pytest

from core.tasks import REPO

WITHOUT_EXTRAS = """
import sys
for name in ("claude_agent_sdk", "mcp", "mcp_types", "uvicorn"):
    sys.modules[name] = None  # Importing it now fails, as if it were not installed.
sys.argv = ["core.cli", *sys.argv[1:]]
from core.cli import main
sys.exit(main())
"""


@pytest.mark.parametrize(
    "command",
    [["play", "--moves", "URR"], ["replay", "--html", "replay.html"], ["list"], ["gallery", "--help"]],
)
def test_starting_needs_no_extras(command, tmp_path):
    result = subprocess.run(
        [sys.executable, "-c", WITHOUT_EXTRAS, *command],
        capture_output=True, text=True, timeout=60, cwd=tmp_path, env=os.environ | {"PYTHONPATH": str(REPO)},
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
