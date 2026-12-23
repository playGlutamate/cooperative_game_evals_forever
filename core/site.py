"""The gallery as a folder of plain files, for GitHub Pages or any other place that serves files.

Every link is relative, so the folder also works from disk. With the address it will have, a link to an
attempt gets a preview: its share card.
"""

from __future__ import annotations

import argparse
import dataclasses
import re
from collections.abc import Callable
from html import escape
from pathlib import Path

from core import browser, cards, gallery, replay
from core.browser import REPOSITORY
from core.errors import UsageError
from core.gallery import Gallery

LINK = re.compile(r'(href|src)="/([a-z]+)/([^"]+)"')
LOCAL_WORDS = "All of it runs on your own machine."
SUFFIXES = {"image/png": ".png", "image/jpeg": ".jpg", "image/svg+xml": ".svg"}


def write(folder: Path, address: str = "", *, games: bool = False) -> int:
    """Fills a new or empty folder, and returns how many files there are.

    With `games`, those that can run in a browser alone are in it to play. That needs a network, for Python.
    """
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise UsageError(f"{folder} is not an empty folder. Name a new one, so that nothing is overwritten")
    shown = Gallery()
    if shown.problem:
        raise UsageError(shown.problem)
    playable = browser.write(folder / "play") if games else {}
    # What this machine lacks, such as an emulator, does not matter to a visitor.
    shown.games = {
        name: dataclasses.replace(
            game, fix="", web=f"play/{playable[game.name]}" if game.name in playable else ""
        )
        for name, game in shown.games.items()
    }
    page, files = shown.html(), {}

    def place(link: re.Match[str]) -> str:
        attribute, what, name = link.groups()
        path, make = _file(shown, what, name, address)
        files[path] = make
        return f'{attribute}="{path}"'

    page = LINK.sub(place, page)
    page = page.replace('"/style.css"', '"style.css"').replace('"/page.js"', '"page.js"')
    about = f'It is open source: <a href="{REPOSITORY}">add your own game, or run it all yourself</a>.'
    if playable:
        about += ' <a href="play/LICENSES.txt">Licenses</a>.'
        # Fetches what the games share while the visitor still chooses one.
        ahead = '<script type="module" src="play/runtime/ahead.js"></script>'
        page = page.replace("</head>", f"{ahead}\n</head>", 1)
    if LOCAL_WORDS not in page:
        raise ValueError(f"the gallery page no longer says {LOCAL_WORDS!r}")
    files["index.html"] = lambda: page.replace(LOCAL_WORDS, about).encode()
    for name in gallery.STATIC:
        files[name[1:]] = (gallery.HERE / name[1:]).read_bytes
    files[".nojekyll"] = lambda: b""  # GitHub Pages then serves every file as it is
    for path, make in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(make())
    return sum(file.is_file() for file in folder.rglob("*"))


def _file(shown: Gallery, what: str, name: str, address: str) -> tuple[str, Callable[[], bytes]]:
    """Where a thing that the gallery's page links to goes, and what makes it."""
    flat = name.replace("/", "-")
    if what in ("poster", "picture"):
        if what == "poster":
            data = gallery.poster(shown.games[name])
        else:
            data = gallery.picture(shown.tasks[name], shown.of(shown.tasks[name]))
        return f"{what}s/{flat}{SUFFIXES[gallery.kind_of(data)]}", lambda: data
    if what == "card":
        return f"cards/{flat}.png", lambda: cards.default_card(shown.attempts[name].path)
    if what == "attempt":
        return f"replays/{flat}.html", lambda: _attempt(shown, name, address).encode()
    player = shown.games[name].player
    if player is None:
        raise ValueError(f"{name} has no page to {what}")
    pages = {"watch": lambda: player.page(player.first), "learn": player.learn_page, "pair": player.pair_page}
    return f"games/{flat}-{what}.html", lambda: pages[what]().encode()


def _attempt(shown: Gallery, name: str, address: str) -> str:
    """One attempt's page. Sites that show previews of links need the full address of a picture."""
    attempt = shown.attempts[name]
    page = replay.replay_page(attempt.path)
    if not address or not attempt.record.has_replay:
        return page
    task = shown.tasks[attempt.record.task]
    tags = {
        "og:title": task.title,
        "og:description": replay.attempt_note(attempt.record),
        "og:image": f"{address.rstrip('/')}/cards/{name}.png",
        "og:url": f"{address.rstrip('/')}/replays/{name}.html",
        "og:type": "website",
        "twitter:card": "summary_large_image",
    }
    words = "".join(f'<meta property="{key}" content="{escape(value)}">\n' for key, value in tags.items())
    return page.replace("<title>", f"{words}<title>", 1)


def cmd_site(args: argparse.Namespace) -> bool:
    count = write(args.folder, args.url or "", games=not args.no_games)
    size = sum(file.stat().st_size for file in args.folder.rglob("*") if file.is_file())
    print(f"wrote {count} files, {size / 1e6:.0f} MB: open {args.folder / 'index.html'}")
    if not args.no_games:
        # Browsers run no Python for a page that was opened from disk.
        print(f"To play too: uv run python -m http.server --bind 127.0.0.1 --directory {args.folder}")
        print("and open http://127.0.0.1:8000/")
    return True


def _address(text: str) -> str:
    if not re.fullmatch(r"https?://[^\s\"<>?#]+", text):
        raise argparse.ArgumentTypeError("it must start with https:// and hold no spaces, ? or #")
    return text


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    site = commands.add_parser("site", help="write the gallery as plain files, to publish or open from disk")
    site.add_argument("folder", type=Path, help="a new folder")
    site.add_argument("--url", type=_address, help="where it will be, for previews of links")
    site.add_argument("--no-games", action="store_true", help="only to watch; needs no network")
    site.set_defaults(run=cmd_site)
