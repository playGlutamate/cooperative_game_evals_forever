import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dendrology_battle.emulator import EMULATOR, library_path


def pytest_collection_modifyitems(items):
    """Without the emulator these cannot run. CI must build it, so there a missing one is a failure."""
    if library_path().is_file() or os.environ.get("CI"):
        return
    here = Path(__file__).parent
    for item in items:
        if here in item.path.parents:
            item.add_marker(pytest.mark.skip(reason=f"build the emulator first: {EMULATOR / 'build.sh'}"))
