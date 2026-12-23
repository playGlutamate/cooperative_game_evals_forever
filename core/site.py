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
MEDIA = Path(__file__).resolve().parent.parent / "docs" / "media"
NAME = "Cooperative Game Evals Forever"
WHY = "Games for people and AI agents, who say what was fun and what was confusing."
WATCH = f"{WHY} Watch recorded attempts by AI models."
PLAY = f"{WHY} Play one in your browser, or watch recorded attempts by AI models."
ADD = f"{REPOSITORY}/blob/main/docs/first-task.md"
YOURS = f"""<article class="tile yours">
<a href="{ADD}"><span class="plus" aria-hidden="true">+</span><strong>Your game here</strong></a>
<p>Small steps, starting from a game that already works.</p></article>"""
OPENING = re.compile(r"<h1>.*?(?=<div class=\"tiles\">)", re.DOTALL)
SOCIAL_SIZE = (1280, 640)
TITLE = re.compile(r"<title>.*?</title>")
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
        for name, game in sorted(shown.games.items(), key=lambda item: item[1].name not in playable)
    }
    shown.last_tile = YOURS
    shown.source = f"{REPOSITORY}/tree/main"
    page, files = shown.html(), {}

    def place(link: re.Match[str]) -> str:
        attribute, what, name = link.groups()
        path, make = _file(shown, what, name, address)
        files[path] = make
        return f'{attribute}="{path}"'

    page = LINK.sub(place, page)
    page = page.replace('"/style.css"', '"style.css"').replace('"/page.js"', '"page.js"')
    words = PLAY if playable else WATCH
    for part, new in (
        (OPENING, _opening(words, records='id="records"' in page)),
        (TITLE, _head(words, address)),
    ):
        if not (old := part.search(page)):
            raise ValueError(f"the gallery page has no {part.pattern}")
        page = page[: old.start()] + new + page[old.end() :]
    if playable:
        # Fetches what the games share while the visitor still chooses one.
        ahead = '<script type="module" src="play/runtime/ahead.js"></script>'
        page = page.replace("</head>", f"{ahead}\n</head>", 1)
        licenses = '<footer><a href="play/LICENSES.txt">Licenses</a></footer>'
        page = page.replace("</body>", f"{licenses}\n</body>", 1)
    files["index.html"] = page.encode
    files["logo.svg"] = (MEDIA / "logo.svg").read_bytes
    files["social_card.png"] = (MEDIA / "social_card.png").read_bytes
    for name in gallery.STATIC:
        files[name[1:]] = (gallery.HERE / name[1:]).read_bytes
    files[".nojekyll"] = lambda: b""  # GitHub Pages then serves every file as it is
    for path, make in files.items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(make())
    return sum(file.is_file() for file in folder.rglob("*"))


def _opening(words: str, *, records: bool) -> str:
    """Who we are. A visitor of the site has not seen the repository."""
    beat = '<a href="#records">Beat a record</a>' if records else ""
    return f"""<h1 class="brand"><img src="logo.svg" alt="" width="512" height="256">{NAME}</h1>
<p>{words}</p>
<p class="ways"><a href="{ADD}">Add your game</a> {beat}
<a href="{REPOSITORY}">GitHub</a></p>
"""


def _head(words: str, address: str) -> str:
    tags = f'<title>{NAME}</title>\n<meta name="description" content="{words}">\n'
    tags += '<link rel="icon" href="logo.svg">'
    if not address:
        return tags
    preview = _preview(
        NAME, words, f"{address.rstrip('/')}/", f"{address.rstrip('/')}/social_card.png", SOCIAL_SIZE
    )
    return f"{tags}\n{preview}"


def _preview(title: str, words: str, page: str, picture: str, size: tuple[int, int]) -> str:
    """What chats and social sites show for a link. They need the full address of the picture."""
    tags = {
        "og:title": title,
        "og:description": words,
        "og:image": picture,
        "og:image:width": str(size[0]),
        "og:image:height": str(size[1]),
        "og:image:alt": title,
        "og:url": page,
        "og:type": "website",
        "twitter:card": "summary_large_image",
    }
    return "".join(f'<meta property="{key}" content="{escape(value)}">\n' for key, value in tags.items())


def _file(shown: Gallery, what: str, name: str, address: str) -> tuple[str, Callable[[], bytes]]:
    """Where a thing that the gallery's page links to goes, and what makes it."""
    flat = name.replace("/", "-")
    if what in ("poster", "thumb", "picture"):
        if what == "poster":
            data = gallery.poster(shown.games[name])
        elif what == "thumb":
            data = gallery.thumb(shown.games[name])
        else:
            data = gallery.picture(shown.tasks[name], shown.of(shown.tasks[name]))
        return f"{what}s/{flat}{SUFFIXES[gallery.kind_of(data)]}", lambda: data
    if what == "moment":
        moment = shown.picks[name].picture(shown.attempts[name])
        return f"moments/{flat}{SUFFIXES[gallery.kind_of(moment)]}", lambda: moment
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
    """One attempt's page, with a preview of its link once the address is known."""
    attempt = shown.attempts[name]
    page = replay.replay_page(attempt.path)
    if not address or not attempt.record.has_replay:
        return page
    top = address.rstrip("/")
    words = _preview(
        shown.tasks[attempt.record.task].title,
        replay.attempt_note(attempt.record),
        f"{top}/replays/{name}.html",
        f"{top}/cards/{name}.png",
        cards.SIZE,
    )
    return page.replace("<title>", f"{words}<title>", 1)


def cmd_site(args: argparse.Namespace) -> bool:
    left_out = {} if args.no_games else browser.missing()
    for name, needs in left_out.items():
        note = f"{name} can only be watched on this site: to play it there, install {needs}"
        if args.every_game:
            raise UsageError(note)
        print(note)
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
    site.add_argument("--every-game", action="store_true", help="stop if a game cannot be made playable")
    site.add_argument("--no-games", action="store_true", help="only to watch; needs no network")
    site.set_defaults(run=cmd_site)
