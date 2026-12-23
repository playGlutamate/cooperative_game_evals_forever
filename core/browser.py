"""Games that run in a browser tab alone, as plain files: `python -m core.browser <folder>`.

Nothing is rewritten for this. Each page is the game's own, and its requests go to the game's own Python
server, which Pyodide runs inside the tab. See `site_page/`.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import io
import json
import multiprocessing
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from http.server import HTTPServer
from pathlib import Path

from core.site_page import bridge
from core.tasks import ENVIRONMENTS, REPO

PAGE = Path(__file__).resolve().parent / "site_page"
PYODIDE = "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz"
PYODIDE_SHA512 = (
    "ef85aad645ce0be08213301fc6e4403bbd359c070230b8dff0daf0bd6a6ef12e"
    "35755317c1798b434e5d601f85e1ee3a01d9c6a34a2aed81d2554a47b286ab2d"
)
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
COUNTED = ("pyodide.asm.wasm", "python_stdlib.zip")
LEFT_OUT = {"tests", "films", "__pycache__"}
CHARSET = '<meta charset="utf-8">'

START = """\
import sys
from unittest import mock

# The build has saved every picture that the page needs, so nothing is drawn here.
sys.modules["PIL"] = mock.MagicMock()

from core.site_page import bridge

server = bridge.start({folders}, {module!r}, {server!r})


def answer(method, path, body):
    return bridge.ask(server, method, path, body)
"""


@dataclass(frozen=True, slots=True)
class BrowserGame:
    """`folders` go on Python's path, relative to the game. `asks` is what the page asks before a move."""

    name: str
    module: str
    server: str
    asks: tuple[str, ...]
    folders: tuple[str, ...] = ("environment",)
    data: tuple[str, ...] = ()

    @property
    def home(self) -> Path:
        return next(ENVIRONMENTS.glob(f"*/*/{self.name}"))


GAMES = (
    BrowserGame(
        "carrot_count_sheep_level_1",
        "carrot_page",
        "PageServer",
        ("api/state", "api/attempts", "api/level"),
        ("page", "environment"),
        ("derived_tasks/basic_play_test/rollouts",),
    ),
    BrowserGame("hush", "hush.server", "GameServer", ("api/state",)),
    BrowserGame("neapholm", "neapholm.server", "GameServer", ("api/view",)),
    BrowserGame("perihelion", "perihelion.server", "GameServer", ("api/state",)),
    BrowserGame(
        "wickerwood", "server", "WoodServer", ("api/view", "api/book"), ("environment/web", "environment")
    ),
)


def _files(game: BrowserGame) -> Iterator[Path]:
    """What the game's server reads, and nothing that only tests or graders need."""
    roots = [game.home / name for name in (*game.folders, *game.data)]
    found = {p for root in roots for p in root.rglob("*") if p.is_file()}
    found |= set((REPO / "interfaces").glob("*.py")) | {PAGE / "bridge.py"}
    return (p for p in sorted(found) if not LEFT_OUT & set(p.relative_to(REPO).parts))


def _pack(game: BrowserGame) -> bytes:
    folders = [f"/repository/{(game.home / name).relative_to(REPO).as_posix()}" for name in game.folders]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
        for file in _files(game):
            # A fixed date, so that the same files always make the same pack.
            pack.writestr(zipfile.ZipInfo(file.relative_to(REPO).as_posix()), file.read_bytes())
        pack.writestr(
            zipfile.ZipInfo("start_game.py"),
            START.format(folders=folders, module=game.module, server=game.server),
        )
    return out.getvalue()


def _get(server: HTTPServer, path: str) -> bytes:
    status, _, body = bridge.ask(server, "GET", path)
    if status != 200:
        raise ValueError(f"{path}: the game's server answered {status}")
    return body


def pages(game: BrowserGame) -> dict[str, bytes]:
    """Every file of the game's page. Imports the game, so `write` calls it in a process of its own."""
    folders = [str(game.home / name) for name in game.folders]
    one, other = (bridge.start(folders, game.module, game.server) for _ in range(2))
    served = getattr(one, "files", None) or importlib.import_module(game.module).FILES
    paths = {*served, *getattr(one, "pictures", ())} - {"/", "/index.html"}
    found = {path.lstrip("/"): _get(one, path) for path in paths}
    # What differs between two new games is left to chance, and only Python can answer it.
    answers = {ask: [_get(server, f"/{ask}") for server in (one, other)] for ask in game.asks}
    first = {ask: mine.decode() for ask, (mine, another) in answers.items() if mine == another}
    data = json.dumps({"game": game.name, "first": first}).replace("<", "\\u003c")
    html = _get(one, "/").decode()
    if html.count(CHARSET) != 1:
        raise ValueError(f"{game.name}: index.html needs one {CHARSET}")
    scripts = f'<script>window.browserGame = {data};</script>\n<script src="../runtime/shim.js"></script>'
    html = html.replace(CHARSET, f"{CHARSET}\n{scripts}")
    return {**found, "index.html": html.encode(), "game.zip": _pack(game)}


def _pyodide() -> dict[str, bytes]:
    with urllib.request.urlopen(PYODIDE, timeout=120) as response:
        packed = response.read()
    if hashlib.sha512(packed).hexdigest() != PYODIDE_SHA512:
        raise ValueError(f"{PYODIDE} is not the file that we know")
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        members = {name: archive.extractfile(f"package/{name}") for name in (*RUNTIME, "README.md")}
        return {name: member.read() for name, member in members.items() if member}


def write(folder: Path) -> dict[str, str]:
    """Writes the games and what they share into `folder`. Returns each game's page, relative to it."""
    runtime = folder / "runtime"
    (runtime / "pyodide").mkdir(parents=True, exist_ok=True)
    python = _pyodide()
    for name, content in python.items():
        (runtime / "pyodide" / name).write_bytes(content)
    (runtime / "sizes.json").write_text(json.dumps({n: len(python[n]) for n in COUNTED}), encoding="utf-8")
    for name in ("shim.js", "worker.js"):
        shutil.copy(PAGE / name, runtime)
    with ProcessPoolExecutor(
        max_tasks_per_child=1, mp_context=multiprocessing.get_context("spawn")
    ) as processes:
        for game, found in zip(GAMES, processes.map(pages, GAMES), strict=True):
            for path, content in found.items():
                target = folder / game.name / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
    return {game.name: f"{game.name}/index.html" for game in GAMES}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m core.browser", description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    for page in write(folder).values():
        print(f"wrote {folder / page}")
    print(f"To try them: {Path(sys.executable).name} -m http.server --bind 127.0.0.1 --directory {folder}")


if __name__ == "__main__":
    main()
