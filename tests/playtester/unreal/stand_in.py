"""Writes headers that stand in for Unreal's, so that a compiler reads the plugin where there is no Unreal.

They hold what we BELIEVE Unreal's interface to be. So this finds a slip of the pen in our code, and proves
nothing about Unreal itself.
"""

import re
import sys
from pathlib import Path

HEADER = Path(__file__).with_name("stand_in.h")


def write(plugin: Path, target: Path) -> None:
    """One file for each header that the plugin includes and does not have. All of them hold the same."""
    source = plugin / "Source/Playtester"
    own = {path.name for path in source.rglob("*.h")}
    for file in source.rglob("*.[ch]*"):
        if file.suffix not in (".h", ".cpp"):
            continue
        for name in re.findall(r'^#include "(.+?)"', file.read_text(encoding="utf-8"), re.MULTILINE):
            if Path(name).name not in own:
                place = target / name
                place.parent.mkdir(parents=True, exist_ok=True)
                place.write_text(f'#include "{HEADER}"\n', encoding="utf-8")


if __name__ == "__main__":
    write(Path(sys.argv[1]), Path(sys.argv[2]))
