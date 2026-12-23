"""Draws the right pictures of the hidden worlds into `watch/true/`, for the page that shows an attempt.

uv run python <path to this file>
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
VERIFIER = HERE / "task" / "verifier"
sys.path.insert(0, str(VERIFIER))

from PIL import Image  # noqa: E402
from truth import Painter  # noqa: E402


def main() -> None:
    folder, number = HERE / "watch" / "true", 0
    folder.mkdir(exist_ok=True)
    for file in sorted((VERIFIER / "hidden").glob("world_*.json.gz")):
        painter = Painter(json.loads(gzip.decompress(file.read_bytes())))
        cameras = file.with_name(file.name.replace("world", "cameras")[:-3])
        for camera in json.loads(cameras.read_text(encoding="utf-8")):
            number += 1
            picture = Image.fromarray(painter.draw(camera))
            picture.save(folder / f"picture_{number:02}.png", optimize=True)
    print(f"wrote {number} pictures to {folder}")


if __name__ == "__main__":
    main()
