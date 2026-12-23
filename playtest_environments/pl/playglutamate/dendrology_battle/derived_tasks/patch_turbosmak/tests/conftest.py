import importlib.util
import os
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
ENVIRONMENT = HERE.parent.parent.parent / "environment"
REPO = HERE.parents[6]

sys.path[:0] = [str(HERE), str(TASK / "verifier"), str(TASK / "solution"), str(ENVIRONMENT)]
READY = importlib.util.find_spec("numpy") is not None


def pytest_ignore_collect(collection_path):
    """The grader needs numpy, which the repository itself does not. CI must have it."""
    if collection_path.name == "test_grader.py" and not READY and not os.environ.get("CI"):
        return True
    return None


@pytest.fixture(scope="session")
def original():
    return (ENVIRONMENT / "rom" / "dendrology_battle.gba").read_bytes()
