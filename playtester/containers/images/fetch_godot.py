"""Puts an official Godot into an image: the program itself, checked against the hashes that its release lists."""

import hashlib
import io
import os
import platform
import ssl
import sys
import urllib.request
import zipfile

RELEASES = os.environ.get("GODOT_RELEASES", "https://github.com/godotengine/godot/releases/download")
CERTIFICATES = "/run/secrets/ca"
TARGET = "/usr/local/bin/godot"


def fetch(address: str) -> bytes:
    # Behind a proxy that opens encrypted connections, the build brings the certificates to trust.
    trusted = ssl.create_default_context(cafile=CERTIFICATES if os.path.isfile(CERTIFICATES) else None)
    with urllib.request.urlopen(address, timeout=60, context=trusted) as answer:
        data: bytes = answer.read()
    return data


def main(version: str) -> None:
    release = version if "-" in version else f"{version}-stable"
    kind = "arm64" if platform.machine() == "aarch64" else "x86_64"
    name = f"Godot_v{release}_linux.{kind}"
    listed = fetch(f"{RELEASES}/{release}/SHA512-SUMS.txt").decode().split("\n")
    hashes = {words[1].lstrip("*"): words[0] for words in map(str.split, listed) if len(words) == 2}
    data = fetch(f"{RELEASES}/{release}/{name}.zip")
    if hashlib.sha512(data).hexdigest() != hashes.get(f"{name}.zip"):
        sys.exit(f"{name}.zip is not the file that its release lists")
    with open(TARGET, "wb") as file:
        file.write(zipfile.ZipFile(io.BytesIO(data)).read(name))
    os.chmod(TARGET, 0o755)
    print(f"Godot {release}")


if __name__ == "__main__":
    main(sys.argv[1])
