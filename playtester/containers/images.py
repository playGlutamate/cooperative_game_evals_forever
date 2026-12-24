"""Builds the images that games run in, on the person's own machine, the first time that one is needed.

An image is named after what is in it, so a change here never meets an old image, and nothing is built twice.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from urllib.parse import urlsplit

from playtester.containers.engine import Engine
from playtester.containers.errors import ContainerError

FOLDER = Path(__file__).parent / "images"
CLOCK = Path(__file__).parents[1] / "screen" / "clock.c"
# What each image takes on the disk and to build, so that nobody wonders whether it hangs.
OURS = {
    "base": "about 170 MB, half a minute",
    "screen": "about 640 MB, one to three minutes",
    "browser": "about 600 MB, one to two minutes",
}
GODOT = re.compile(r"^godot:(4\.\d+(?:\.\d+)?(?:-[a-z]+\d*)?)$")
OUR_NAME = re.compile(r"^playtester/(\w+)(?::[\w.-]+)?$")
PACKAGE = re.compile(r"^[a-z0-9][a-z0-9.+:=~-]*$")
RUN = "RUN --mount=type=secret,id=ca,mode=0444"
_building = threading.Lock()


def say_on_stderr(line: str) -> None:
    print(line, file=sys.stderr, flush=True)


def _build_environment(engine: Engine) -> tuple[list[str], dict[str, str]]:
    """What a build needs to reach the internet behind a proxy. Nothing of it stays in the image."""
    env = {**os.environ, "BUILDX_NO_DEFAULT_ATTESTATIONS": "1", "DOCKER_BUILDKIT": "1"}
    proxy = env.get("https_proxy") or env.get("HTTPS_PROXY")
    if not proxy:
        return [], env
    env["https_proxy"] = proxy
    arguments = ["--build-arg", "https_proxy"]
    if none := env.get("no_proxy") or env.get("NO_PROXY"):
        env["no_proxy"] = none
        arguments += ["--build-arg", "no_proxy"]
    if urlsplit(proxy).hostname in ("localhost", "127.0.0.1", "::1"):
        arguments += ["--network", "host"]
    certificates = env.get("SSL_CERT_FILE")
    if certificates and Path(certificates).is_file():
        arguments += ["--secret", f"id=ca,src={certificates}"]
    return arguments, env


@contextlib.contextmanager
def _one_build() -> Iterator[None]:
    """One at a time, also among several programs of the same person: the others find the image ready."""
    person = os.getuid() if hasattr(os, "getuid") else "all"
    with _building, open(Path(tempfile.gettempdir()) / f"playtester-build-{person}.lock", "a+b") as file:
        if sys.platform == "win32":
            import msvcrt

            while True:
                with contextlib.suppress(OSError):
                    file.seek(0)
                    msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                time.sleep(0.2)
        else:
            import fcntl

            fcntl.flock(file, fcntl.LOCK_EX)
        # Closing the file opens the lock, and so does the end of the program, however it comes.
        yield


def _digest(*parts: bytes) -> str:
    whole = hashlib.sha256()
    for part in parts:
        whole.update(hashlib.sha256(part).digest())
    return whole.hexdigest()[:12]


def platform_of(arguments: Sequence[str]) -> str:
    return next((word for word in arguments if word.startswith("linux/")), "another processor")


def _build(
    engine: Engine, tags: Sequence[str], context: Path, dockerfile: Path, more: Sequence[str],
    say: Callable[[str], None],
) -> None:  # fmt: skip
    arguments, env = _build_environment(engine)
    command = ["build", *arguments, *more, "-f", str(dockerfile)]
    for tag in tags:
        command += ["-t", tag]
    started = time.monotonic()
    done = engine.follow([*command, str(context)], lambda _: None, env)
    if b"exec format error" in done.stdout:
        raise ContainerError(
            f"the game is built for {platform_of(more)}, and this machine cannot run such programs yet",
            f"{engine.name} run --privileged --rm docker.io/tonistiigi/binfmt --install all, "
            f"or export the game for {engine.architecture}",
        )
    if done.returncode != 0:
        raise ContainerError(
            f"the image {tags[0]} could not be built:\n{done.stdout.decode(errors='replace')[-3000:]}",
            "read the last lines above; building needs the internet, and playing does not",
        )
    if engine.name == "podman":
        # It keeps the stage with the compiler, which nobody needs again.
        # What another program still uses stays, and goes with a later build.
        with contextlib.suppress(ContainerError):
            engine.run("image", "prune", "-f", "--filter", "label=playtester=image", timeout=300)
    say(f"Built {tags[0]} in {time.monotonic() - started:.0f} seconds.")


def _ours(engine: Engine, stage: str, platform: str, say: Callable[[str], None]) -> str:
    if stage not in OURS:
        raise ContainerError(f"there is no image playtester/{stage}", f"use one of: {', '.join(OURS)}")
    files = {name: (FOLDER / name).read_bytes() for name in ("Dockerfile", "chromium.sh", "packages.sh")}
    files["clock.c"] = CLOCK.read_bytes() if CLOCK.is_file() else b""
    parts = [name.encode() + b"\0" + data for name, data in files.items()]
    name = f"playtester/{stage}:{_digest(*parts, platform.encode())}"
    with _one_build():
        if engine.has_image(name):
            return name
        say(f"Building the image playtester/{stage}, only this once: {OURS[stage]}.")
        with tempfile.TemporaryDirectory(prefix="playtester-build-") as folder:
            context = Path(folder).resolve()
            for file, data in files.items():
                # Git on Windows may have changed the line ends, and no shell in Linux takes those.
                (context / file).write_bytes(data.replace(b"\r\n", b"\n"))
                (context / file).chmod(0o755)
            more = ["--target", stage]
            if platform:
                more += ["--platform", platform]
            tags = [name, f"playtester/{stage}:latest"]
            _build(engine, tags, context, context / "Dockerfile", more, say)
    return name


def ensure_image(
    engine: Engine,
    image: str = "screen",
    *,
    packages: Sequence[str] = (),
    dockerfile: Path | None = None,
    platform: str = "",
    say: Callable[[str], None] = say_on_stderr,
) -> str:
    """The name of an image that is ready to run. Builds what is missing and says so.

    `image` is `base`, `screen`, `browser`, `godot:4.5.1` (or another version: `screen` with that engine), or
    any image that holds python3. `packages` are Ubuntu packages to add.
    A `dockerfile` of your own replaces `image`, and may start with `FROM playtester/screen`.
    """
    if dockerfile is not None:
        return _from_dockerfile(engine, dockerfile, platform, say)
    godot = GODOT.match(image)
    name = _ours(engine, "screen" if godot else image, platform, say) if godot or image in OURS else image
    if godot:
        steps = f"COPY fetch_godot.py /tmp/\n{RUN} python3 /tmp/fetch_godot.py {godot[1]}\n"
        say_what = f"Fetching Godot {godot[1]} for the image, only this once."
        name = _on_top(engine, name, "godot", steps, platform, say, say_what)
    if not packages:
        return name
    if wrong := [p for p in packages if not PACKAGE.match(p)]:
        raise ContainerError(f"{wrong[0]!r} is not the name of an Ubuntu package", "correct `packages`")
    if not godot and image not in OURS:
        raise ContainerError(
            f"`packages` can only be added to {', '.join(OURS)}", "install them in your own image"
        )
    steps = f"{RUN} playtester-packages {' '.join(sorted(packages))}\n"
    say_what = f"Adding {', '.join(packages)} to the image, only this once."
    return _on_top(engine, name, "more", steps, platform, say, say_what)


def _on_top(
    engine: Engine,
    start: str,
    name: str,
    steps: str,
    platform: str,
    say: Callable[[str], None],
    say_what: str,
) -> str:
    """One of our images with a few steps more."""
    text = f"FROM {start}\n{steps}"
    files = {f.name: f.read_bytes() for f in FOLDER.glob("*.py")}
    whole = f"playtester/{name}:{_digest(text.encode(), *files.values())}"
    with _one_build():
        if not engine.has_image(whole):
            say(say_what)
            with tempfile.TemporaryDirectory(prefix="playtester-build-") as folder:
                context = Path(folder).resolve()
                for file, data in files.items():
                    (context / file).write_bytes(data.replace(b"\r\n", b"\n"))
                (context / "Dockerfile").write_text(text, encoding="utf-8")
                more = ["--platform", platform] if platform else []
                _build(engine, [whole], context, context / "Dockerfile", more, say)
    return whole


def _from_dockerfile(engine: Engine, dockerfile: Path, platform: str, say: Callable[[str], None]) -> str:
    """Built each time: the engine's own cache knows best whether something changed, and is quick."""
    try:
        text = dockerfile.read_text(encoding="utf-8")
    except OSError as error:
        raise ContainerError(f"{dockerfile} cannot be read: {error}", "correct `dockerfile`") from error
    for start in re.findall(r"(?im)^\s*FROM\s+(?:--\S+\s+)*(\S+)", text):
        if ours := OUR_NAME.match(start):
            _ours(engine, ours[1], platform, say)
    name = f"playtester/own:{_digest(str(dockerfile.resolve()).encode())}"
    with _one_build():
        more = ["--platform", platform] if platform else []
        _build(engine, [name], dockerfile.resolve().parent, dockerfile.resolve(), more, say)
    return name


def our_images(engine: Engine) -> list[tuple[str, str]]:
    """The name and the size of every image that we built."""
    listed = engine.run("image", "ls", "--format", "{{.Repository}}:{{.Tag}}\t{{.Size}}").stdout.decode()
    pairs = [line.split("\t") for line in listed.splitlines() if "\t" in line]
    return [(n, size) for n, size in pairs if n.removeprefix("localhost/").startswith("playtester/")]


def remove_images(engine: Engine) -> int:
    """Removes every image that we built. The next run builds what it needs again."""
    ours = [name for name, _ in our_images(engine)]
    if ours:
        engine.run("image", "rm", "-f", *ours, timeout=300)
    return len(ours)
