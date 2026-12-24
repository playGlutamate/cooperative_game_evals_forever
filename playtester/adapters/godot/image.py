"""An image with Godot in it, for machines that have none, such as those of GitHub Actions."""

from __future__ import annotations

from pathlib import Path

# The last release of each version. A version that is not here is fetched as it first came out.
LATEST = {(4, 4): "4.4.1", (4, 5): "4.5.2", (4, 6): "4.6.3", (4, 7): "4.7.2"}
NEWEST = (4, 8)

DOCKERFILE = """\
# Written by playtester. It fetches Godot from the project's own releases and compares the checksum.
FROM playtester/screen
COPY fetch.py /tmp/fetch.py
RUN --mount=type=secret,id=ca,mode=0444 python3 /tmp/fetch.py {release} /usr/local/bin/godot
"""


def write(root: Path, version: tuple[int, int] | None) -> Path:
    """Puts the Dockerfile and what it needs into .playtester, and says where."""
    version = version or NEWEST
    release = LATEST.get(version, "{}.{}".format(*version))
    folder = root / ".playtester" / f"godot-{release}"
    folder.mkdir(parents=True, exist_ok=True)
    (root / ".playtester" / ".gitignore").write_text("*\n", encoding="utf-8")
    (folder / "fetch.py").write_bytes((Path(__file__).parent / "fetch.py").read_bytes())
    file = folder / "Dockerfile"
    file.write_text(DOCKERFILE.format(release=release), encoding="utf-8")
    return file
