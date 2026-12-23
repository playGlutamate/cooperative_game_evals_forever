"""An attempt at this task: each drawn picture beside the right one, and the wrong pixels.

The right pictures are in `true/`, drawn by `make/true_pictures.py`. A test draws them again.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "environment" / "web"))

from answer_page import build, picture, read  # noqa: E402


def page_of(folder: Path, note: str) -> str:
    record = read(folder)
    # Without a painter that can be run there is no count at all.
    files = sorted((HERE / "true").glob("picture_*.png"))
    shares = record["verdict"]["metrics"].get("right_pixels") or [0.0] * len(files)
    pictures = []
    for file, share in zip(files, shares, strict=True):
        drawn = folder / "shown" / file.name
        given = picture(drawn) if drawn.is_file() else None
        pictures.append({"true": picture(file), "given": given, "share": share})
    return build(record, note, HERE / "page.js", pictures=pictures)
