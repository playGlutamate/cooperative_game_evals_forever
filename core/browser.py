"""Games that run in a browser tab alone, as plain files. `core.cli site` puts them on the site.

Nothing is rewritten for this. Each page is the game's own, and its requests go to the game's own Python
server, which Pyodide runs inside the tab. See `site_page/`.
"""

from __future__ import annotations

import hashlib
import importlib
import io
import json
import multiprocessing
import shutil
import subprocess
import tarfile
import tempfile
import tomllib
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from html import escape
from http.server import HTTPServer
from pathlib import Path

from core.errors import UsageError
from core.site_page import bridge
from core.tasks import ENVIRONMENTS, REPO

PAGE = Path(__file__).resolve().parent / "site_page"
REPOSITORY = "https://github.com/playGlutamate/cooperative_game_evals_forever"
VERSION = "314.0.8"
PYODIDE = f"https://registry.npmjs.org/pyodide/-/pyodide-{VERSION}.tgz"
PYODIDE_SHA512 = (
    "ef85aad645ce0be08213301fc6e4403bbd359c070230b8dff0daf0bd6a6ef12e"
    "35755317c1798b434e5d601f85e1ee3a01d9c6a34a2aed81d2554a47b286ab2d"
)
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
COUNTED = ("pyodide.asm.wasm", "python_stdlib.zip")
PACKED = {".py", ".toml", ".json", ".txt", ".png", ".html", ".css", ".js"}
LEFT_OUT = {"tests", "films", "__pycache__"}
INVITATION, ADD = "Join in", "docs/first-contributions.md"
# Deeproot's page allows only what is written in it. On the site it also needs our scripts and its Python.
STRICT = "script-src 'unsafe-inline'"
OPEN = "script-src 'self' 'unsafe-inline'; worker-src 'self'"
CHARSET = '<meta charset="utf-8">'

LICENSES = """\
What this folder hands out, and under which license.

Pyodide {version}, in runtime/pyodide/. Unchanged.
  License: Mozilla Public License 2.0, https://www.mozilla.org/MPL/2.0/
  Source:  https://github.com/pyodide/pyodide/tree/{version}

CPython {python}, inside pyodide.asm.wasm and python_stdlib.zip. Built and changed by the Pyodide project.
  License: Python Software Foundation License 2, https://docs.python.org/3/license.html
  Source:  https://github.com/python/cpython/tree/v{python}
  Pyodide's source, above, has its changes and says which libraries are built in.

The games.
  License: the code is under the Apache License 2.0, https://www.apache.org/licenses/LICENSE-2.0
           Art has its own license in each game. Carrot Count Sheep's is CC BY-NC 4.0: no commercial use.
  Source:  {repository}
"""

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
    invitation: str = INVITATION
    add: str = ADD

    @property
    def home(self) -> Path:
        return next(ENVIRONMENTS.glob(f"*/*/{self.name}"))


GAMES = (
    BrowserGame(
        "carrot_count_sheep_level_1",
        "carrot_page",
        "PageServer",
        ("api/state", "api/attempts", "api/level", "api/levels"),
        ("page", "environment"),
        ("community_levels", "derived_tasks/basic_play_test/rollouts"),
        "Add your own level",
        "playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels/README.md",
    ),
    BrowserGame(
        "hush",
        "crew.page",
        "PageServer",
        ("api/state",),
        invitation="Help build dive links",
        add="docs/first-contributions.md#a-little-code-a-game",
    ),
    BrowserGame("neapholm", "neapholm.server", "GameServer", ("api/view",)),
    BrowserGame(
        "perihelion",
        "perihelion_page",
        "PageServer",
        ("api/state", "api/levels"),
        ("page", "environment"),
        ("community_levels",),
        "Add your own level",
        "playtest_environments/pl/playglutamate/perihelion/community_levels/README.md",
    ),
    BrowserGame(
        "deeproot",
        "live",
        "make_server",
        ("api/state",),
        ("environment/web", "environment"),
        # The bot that plays beside a person.
        tuple(
            f"reference_bot/{name}"
            for name in ("partner.py", "shelter.py", "pair.py", "bot.py", "training/pair/agreeing.json")
        ),
    ),
    BrowserGame(
        "wickerwood", "server", "WoodServer", ("api/view", "api/book"), ("environment/web", "environment")
    ),
)


@dataclass(frozen=True, slots=True)
class BuiltGame:
    """A game that needs no Python in the tab: its own script writes the whole page into a folder.

    The script copies files as they lie there, even ones that git does not know: publish a clean checkout.
    """

    name: str
    script: str
    tool: str
    install: str

    @property
    def home(self) -> Path:
        return next(ENVIRONMENTS.glob(f"*/*/{self.name}"))


BUILT = (
    BuiltGame(
        "dendrology_battle", "browser/build.sh", "emcc", "Emscripten, such as `apt install emscripten`"
    ),
)


def _files(game: BrowserGame) -> list[Path]:
    """What the game's server reads: no tests, no transcripts, and nothing that git does not know."""
    folders = [str((game.home / name).relative_to(REPO)) for name in (*game.folders, *game.data)]
    bridge_file = str((PAGE / "bridge.py").relative_to(REPO))
    listing = [
        "git",
        "-C",
        str(REPO),
        "ls-files",
        "-z",
        "--",
        *folders,
        ":(glob)interfaces/*.py",
        bridge_file,
    ]
    try:
        names = subprocess.run(listing, capture_output=True, check=True).stdout.decode().split("\0")
    except (OSError, subprocess.CalledProcessError) as error:
        raise UsageError(
            "the games are packed from what git knows, so this needs a clone of the repository"
        ) from error
    found = [REPO / name for name in sorted(filter(None, names))]
    found = [p for p in found if p.suffix in PACKED and not LEFT_OUT & set(p.relative_to(REPO).parts)]
    if links := [str(p.relative_to(REPO)) for p in found if p.is_symlink()]:
        raise UsageError(f"a link could lead out of the repository, so it is not packed: {', '.join(links)}")
    return found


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
    server = bridge.start(folders, game.module, game.server)
    served = getattr(server, "files", None) or getattr(importlib.import_module(game.module), "FILES", ())
    paths = {*served, *getattr(server, "pictures", ())} - {"/", "/index.html"}
    found = {path.lstrip("/"): _get(server, path) for path in paths}
    first = {ask: _get(server, f"/{ask}").decode() for ask in game.asks}
    data = json.dumps({"game": game.name, "first": first}).replace("<", "\\u003c")
    html = _get(server, "/").decode().replace(STRICT, OPEN)
    if html.count(CHARSET) != 1:
        raise ValueError(f"{game.name}: index.html needs one {CHARSET}")
    scripts = f'<script>window.browserGame = {data};</script>\n<script src="../runtime/shim.js"></script>'
    html = html.replace(CHARSET, f"{CHARSET}\n{scripts}")
    index = _frame(game.home, game.invitation, game.add)
    return {**found, "index.html": index.encode(), "game.html": html.encode(), "game.zip": _pack(game)}


def _pyodide() -> dict[str, bytes]:
    without = "leave the games out with --no-games"
    try:
        with urllib.request.urlopen(PYODIDE, timeout=120) as response:
            packed = response.read()
    except OSError as error:
        why = f"The games need Python for browsers from {PYODIDE}, which did not arrive ({error})"
        raise UsageError(f"{why}. Check the network and try again, or {without}") from error
    if hashlib.sha512(packed).hexdigest() != PYODIDE_SHA512:
        raise UsageError(f"{PYODIDE} is not the file that we know, so it was not used. You can {without}")
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        members = {name: archive.extractfile(f"package/{name}") for name in RUNTIME}
        return {name: member.read() for name, member in members.items() if member}


def _frame(home: Path, invitation: str, add: str) -> str:
    """The page around a game: a bar that leads back to all games, and on to taking part."""
    settings = (home / "environment" / "environment.toml").read_text(encoding="utf-8")
    title = escape(tomllib.loads(settings)["title"])
    frame = (PAGE / "frame.html").read_text(encoding="utf-8")
    return frame.format(title=title, add=f"{REPOSITORY}/blob/main/{add}", invitation=invitation)


def missing() -> dict[str, str]:
    """The games that this machine cannot build for the browser, and what they need."""
    return {
        game.name: game.install
        for game in BUILT
        if shutil.which(game.tool) is None or shutil.which("sh") is None
    }


def _build(game: BuiltGame, target: Path) -> None:
    done = subprocess.run(["sh", str(game.home / game.script), str(target)], capture_output=True, text=True)
    if done.returncode:
        raise UsageError(f"{game.name} could not be built for the browser:\n{done.stderr[-2000:].strip()}")
    (target / "index.html").rename(target / "game.html")
    index = _frame(game.home, INVITATION, ADD)
    (target / "index.html").write_text(index, encoding="utf-8")


def write(folder: Path) -> dict[str, str]:
    """Writes the games and what they share into `folder`. Returns each game's page, relative to it.

    Leaves out what is `missing()`. If anything fails, nothing is written.
    """
    with tempfile.TemporaryDirectory() as name:
        # A folder in it, as only its owner may read the temporary one, and a copy would keep that.
        ready = Path(name) / "play"
        ready.mkdir()
        made = _fill(ready)
        shutil.copytree(ready, folder, dirs_exist_ok=True)
    return made


def _fill(folder: Path) -> dict[str, str]:
    python = _pyodide()
    runtime = folder / "runtime"
    (runtime / "pyodide").mkdir(parents=True, exist_ok=True)
    for name, content in python.items():
        (runtime / "pyodide" / name).write_bytes(content)
    sizes = {name: len(python[name]) for name in COUNTED}
    about = json.dumps({"version": VERSION, "sizes": sizes, "without": [game.name for game in BUILT]})
    (runtime / "sizes.json").write_text(about, encoding="utf-8")
    number = json.loads(python["pyodide-lock.json"])["info"]["python"]
    notice = LICENSES.format(repository=REPOSITORY, version=VERSION, python=number)
    left_out = missing()
    built = [game for game in BUILT if game.name not in left_out]
    notice += "".join(f"\n{game.name}: see {game.name}/LICENSES.txt.\n" for game in built)
    (folder / "LICENSES.txt").write_text(notice, encoding="utf-8")
    shutil.copy(REPO / "docs" / "media" / "logo.svg", folder)
    for name in ("shim.js", "worker.js", "ahead.js", "keep.js"):
        shutil.copy(PAGE / name, runtime)
    with ProcessPoolExecutor(
        max_tasks_per_child=1, mp_context=multiprocessing.get_context("spawn")
    ) as processes:
        building = [processes.submit(_build, game, folder / game.name) for game in built]
        for game, found in zip(GAMES, processes.map(pages, GAMES), strict=True):
            for path, content in found.items():
                target = folder / game.name / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        for build in building:
            build.result()
    return {game.name: f"{game.name}/index.html" for game in [*GAMES]} | {
        game.name: f"{game.name}/index.html" for game in built
    }
