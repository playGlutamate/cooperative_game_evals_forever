"""Fetches a release of Godot and compares its checksum: `python3 fetch.py 4.5.2 /usr/local/bin/godot`."""

from __future__ import annotations

import hashlib
import io
import os
import platform
import ssl
import sys
import urllib.request
import zipfile
from pathlib import Path

PLACE = "https://github.com/godotengine/godot/releases/download"
CERTIFICATES = "/run/secrets/ca"


def get(address: str) -> bytes:
    trusted = CERTIFICATES if os.path.isfile(CERTIFICATES) else None
    context = ssl.create_default_context(cafile=trusted)
    with urllib.request.urlopen(address, context=context, timeout=300) as answer:
        content: bytes = answer.read()
    return content


def fetch(release: str, target: Path, place: str = PLACE) -> None:
    machine = "arm64" if platform.machine() in ("aarch64", "arm64") else "x86_64"
    program = f"Godot_v{release}-stable_linux.{machine}"
    base = f"{place}/{release}-stable"
    sums = get(f"{base}/SHA512-SUMS.txt").decode()
    wanted = {name: digest for digest, name in (line.split() for line in sums.splitlines() if line.strip())}
    packed = get(f"{base}/{program}.zip")
    if hashlib.sha512(packed).hexdigest() != wanted.get(f"{program}.zip"):
        raise SystemExit(f"{program}.zip does not have the checksum that the release names")
    with zipfile.ZipFile(io.BytesIO(packed)) as files:
        target.write_bytes(files.read(program))
    target.chmod(0o755)


if __name__ == "__main__":
    fetch(sys.argv[1], Path(sys.argv[2]))
