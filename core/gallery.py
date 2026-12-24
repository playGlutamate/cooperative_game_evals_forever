"""One local page with a poster for each game, and buttons that watch it, play it and show its tasks.

Everything on it comes from the repository: `environment.toml`, `task.toml` and the recorded attempts. A game
may bring a `poster.jpg` beside its `environment/`, and a task a `picture.jpg` beside its README. Without one,
the picture comes from a recorded attempt, from the game itself, or is drawn from the name.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import IO
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from core import cards, doctor, films, ladder, picks, play, records, replay, tasks
from core.errors import InfraError, UsageError
from core.first_look import first_look
from core.listing import Facts, facts, starters
from core.probes import UnavailableError
from core.rollouts import BAD_DATA, Catalog, PostedRollout, load_catalog
from core.tasks import Task
from interfaces.serialization import JsonObject

HERE = Path(__file__).resolve().parent / "gallery_page"
HOST = "127.0.0.1"
MAX_BODY = 1024
START_SEC = 30
TRIES = 3
# What a stranger should meet first: fun within one tap, then the quickest way to make something.
LEAD = ("perihelion", "carrot_count_sheep_level_1")
POSTER = (800, 500)
THUMB_WIDTH = 560  # twice what a card is wide on most screens
STATIC = {"/style.css": "text/css; charset=utf-8", "/page.js": "text/javascript; charset=utf-8"}
LADDER_FILES = {"/ladder.css": "text/css; charset=utf-8", "/ladder.js": "text/javascript; charset=utf-8"}
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
# Pages of games and attempts may run their own scripts, but cannot reach this server or start anything.
SEALED = "sandbox allow-scripts allow-downloads"
SHOWN = 4  # tasks of a game before "more"
PALETTES = (
    ("#17324d", "#f2b134", "#ed553b", "#f6e8cf"), ("#2b2d42", "#ef6f6c", "#56e39f", "#f7f1e1"),
    ("#0b4f4a", "#ffb400", "#f6511d", "#e9f2dc"), ("#472d5b", "#ff9b71", "#ffd97d", "#e8f0f2"),
    ("#243b1f", "#e4b363", "#e0533d", "#efefd0"), ("#5a1f33", "#f3a712", "#7fc6a4", "#f8ecd7"),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class GameCard:
    """What the page says about one game. `fix` is the command that makes it run here, if it does not yet."""

    id: str
    title: str
    about: str
    home: Path
    in_browser: bool
    in_terminal: bool
    fix: str
    player: films.Player | None
    # On a published site: the address of a version that runs in the browser alone, or "" if there is none.
    web: str | None = None

    @property
    def name(self) -> str:
        return self.home.name

    @property
    def short(self) -> str:
        """For a small card: `Some Game, level 1` is just `Some Game`."""
        return re.sub(r", level \d+$", "", self.title)


def games() -> list[GameCard]:
    problems = {n.name.removeprefix("game "): n.fix or n.detail for n in doctor.game_needs() if not n.ok}
    players, playable = films.players(), play.games()
    found = []
    for file in sorted(tasks.ENVIRONMENTS.glob("*/*/*/environment/environment.toml")):
        settings, home = tomllib.loads(file.read_text(encoding="utf-8")), file.parent.parent
        controls = set(settings.get("controls", ())) if home.name in playable else set()
        found.append(
            GameCard(
                str(settings["id"]), str(settings["title"]), str(settings["description"]), home,
                bool(controls & {"keyboard", "mouse"}), "terminal" in controls,
                problems.get(home.name, ""), players.get(home.name),
            )
        )  # fmt: skip
    return sorted(found, key=_place)


def _place(game: GameCard) -> tuple[int, bool, int]:
    """The best first games lead. Then come games with a film to watch, and those with the most tasks."""
    lead = LEAD.index(game.name) if game.name in LEAD else len(LEAD)
    return lead, game.player is None, -len(list(game.home.glob("derived_tasks/*/task")))


# --- pictures ---


def drawn(name: str, title: str = "") -> bytes:
    """A poster made of one tile for each letter of the name, always the same for the same name."""
    seed = hashlib.sha256(name.encode()).digest()
    ground, *inks = PALETTES[seed[0] % len(PALETTES)]
    letters = [c for c in name.lower() if c.isalnum()] or ["?"]
    size, tiles = 100, []
    for n in range(8 * 5):
        x, y, letter = n % 8 * size, n // 8 * size, ord(letters[n % len(letters)]) + n // len(letters)
        ink, turn = inks[(letter + n) % 3], letter * 90 % 360
        shape = (
            f'<path d="M0 0H100A100 100 0 0 1 0 100Z" fill="{ink}"/>',
            f'<circle cx="50" cy="50" r="34" fill="{ink}"/><circle cx="50" cy="50" r="14" fill="{ground}"/>',
            f'<path d="M0 0L100 100H0Z" fill="{ink}"/>',
            f'<path d="M0 20H100M0 50H100M0 80H100" stroke="{ink}" stroke-width="14"/>',
            f'<path d="M0 100A50 50 0 0 1 100 100ZM0 50A50 50 0 0 1 100 50Z" fill="{ink}"/>',
        )[letter % 5]
        tiles.append(f'<g transform="translate({x} {y}) rotate({turn} 50 50)">{shape}</g>')
    words = ""
    if title:
        lines = _wrap(title, 16)[:3]
        top = 500 - 40 - 76 * (len(lines) - 1)
        rows = "".join(f'<tspan x="36" y="{top + 76 * n}">{escape(t)}</tspan>' for n, t in enumerate(lines))
        words = (
            f'<rect y="{top - 90}" width="800" height="{500 - top + 90}" fill="{ground}"/>'
            f'<text font-family="system-ui, sans-serif" font-weight="800" font-size="72" fill="{inks[2]}">'
            f"{rows}</text>"
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" width="800" height="500">'
        f'<rect width="800" height="500" fill="{ground}"/>{"".join(tiles)}{words}</svg>'
    ).encode()


def _wrap(text: str, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + len(word) >= width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def kind_of(picture: bytes) -> str:
    if picture[:4] == b"RIFF" and picture[8:12] == b"WEBP":
        return "image/webp"
    for start, kind in ((b"\x89PNG", "image/png"), (b"\xff\xd8", "image/jpeg"), (b"<svg", "image/svg+xml")):
        if picture.startswith(start):
            return kind
    raise ValueError("not a PNG, JPEG, WebP or SVG picture")


def poster(game: GameCard) -> bytes:
    file = game.home / "poster.jpg"
    if file.is_file():
        return file.read_bytes()
    look = first_look(game.home / "environment")
    return (_framed(look) if look else None) or drawn(game.name, game.title)


def _framed(look: bytes) -> bytes | None:
    """The whole picture, in front of itself out of focus. None if it is not a picture."""
    try:
        with Image.open(io.BytesIO(look)) as image:
            whole = image.convert("RGB")
    except (OSError, ValueError):
        return None
    out = ImageOps.fit(whole, POSTER).filter(ImageFilter.GaussianBlur(30))
    out = ImageEnhance.Brightness(out).enhance(0.6)
    # Small pictures are pixel art, and stay crisp when they grow.
    how = Image.Resampling.LANCZOS if whole.width > 320 else Image.Resampling.NEAREST
    front = ImageOps.contain(whole, POSTER, how)
    out.paste(front, ((POSTER[0] - front.width) // 2, (POSTER[1] - front.height) // 2))
    data = io.BytesIO()
    out.save(data, "PNG")
    return data.getvalue()


def thumb(game: GameCard) -> bytes:
    """The poster at the size of a card on the first screen, so that the page opens fast on a phone."""
    data = poster(game)
    if kind_of(data) == "image/svg+xml":
        return data
    with Image.open(io.BytesIO(data)) as image:
        small = image.convert("RGB")
    small.thumbnail((THUMB_WIDTH, THUMB_WIDTH), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    small.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return out.getvalue()


def picture(task: Task, attempts: list[PostedRollout]) -> bytes:
    """The task's own picture, or a moment from the middle of a recorded attempt, or a drawing."""
    file = task.path / "picture.jpg"
    if file.is_file():
        return file.read_bytes()
    best = sorted(attempts, key=lambda a: (not a.record.verdict.passed, a.record.run_id))
    return next((p for a in best if (p := _moment(a.path))), None) or drawn(task.path.name)


def moving(task: Task) -> bytes | None:
    """A few seconds of the task, `moving.webp` beside its picture. Only the ladder shows it."""
    file = task.path / "moving.webp"
    return file.read_bytes() if file.is_file() else None


def ladder_file(file: Path) -> str:
    """The ladder as one page that needs no server. An attempt is then watched with a command."""
    shown = Gallery()
    told = ladder.told(shown.catalog)
    for step in told["steps"]:
        task = shown.tasks[step["id"]]
        clip = moving(task)
        step["picture"] = _inside(picture(task, shown.of(task)))
        step["moving"] = _inside(clip) if clip else ""
    told["again"] = f"{doctor.CLI} list ladder --html {file.name}"
    return ladder.page(told, whole=True)


def _inside(data: bytes) -> str:
    return f"data:{kind_of(data)};base64,{base64.b64encode(data).decode()}"


@cache
def _moment(folder: Path) -> bytes | None:
    try:
        if frames := replay.saved_frames(folder):
            return frames[len(frames) // 2].read_bytes()
        recorded, _ = replay.open_replay(folder)
        states = list(replay.render_states(recorded))
    except (*BAD_DATA, UnavailableError, NotImplementedError):
        return None
    return states[len(states) // 2]


# --- the page ---


def _button(kind: str, words: str, about: str, href: str = "", *, here: bool = False, **data: str) -> str:
    """A link opens a new tab, unless `here`."""
    extra = "".join(f' data-{k}="{escape(v)}"' for k, v in data.items())
    inside = f'{escape(words)}<span class="unseen"> {escape(about)}</span>'
    if href:
        tab = "" if here else ' target="_blank" rel="noopener"'
        return f'<a class="button {kind}" href="{escape(href)}"{tab}>{inside}</a>'
    return f'<button class="button {kind}" type="button"{extra}>{inside}</button>'


def _command(what: str, command: str) -> str:
    return (
        f'<div class="command"><p>{escape(what)}</p><div><code>{escape(command)}</code>'
        f'<button type="button" data-copy="{escape(command)}">Copy<span class="unseen"> the command</span>'
        f"</button></div></div>"
    )


def _result(attempt: PostedRollout, task: Task) -> str:
    verdict = attempt.record.verdict
    names = [p.model for p in attempt.record.players]
    if task.competitive and verdict.passed:
        winner = "Draw" if verdict.winner is None else f"{names[verdict.winner]} won"
        return f"{' against '.join(names)}: {winner}"
    return f"{attempt.record.model} {'passed' if verdict.passed else 'did not pass'}"


def _attempts(task: Task, attempts: list[PostedRollout]) -> str:
    if not attempts:
        return ""  # `_untried` says it once for the whole game
    rows = []
    for attempt in attempts:
        words, more = _result(attempt, task), attempt.record.verdict.summary
        old = "" if attempt.current else " This was an older version of the task."
        mark = "won" if attempt.record.verdict.passed else "lost"
        text = f"<b>{escape(words)}</b><small>{escape(more + old)}</small>"
        if attempt.record.has_replay or films.watcher(task):
            link = f"/attempt/{attempt.record.run_id}"
            text = f'<a href="{escape(link)}" target="_blank" rel="noopener">{text}</a>'
        if attempt.record.has_replay and not films.watcher(task):
            card = escape(f"/card/{attempt.record.run_id}")
            text += (
                f'<a class="share" href="{card}" target="_blank" rel="noopener">Picture to share'
                f'<span class="unseen">: {escape(words)}</span></a>'
            )
        rows.append(f'<li class="{mark}">{text}</li>')
    return f'<ul class="attempts">{"".join(rows)}</ul>'


def _known(known: Facts | None) -> str:
    """How long it takes, and what it needs beside Docker and a model, which the page says once."""
    if known is None:
        return ""
    first = '<span class="first">Good first task</span> ' if known.starter else ""
    words = "; ".join([known.length, *known.needs])
    return f'<p class="facts">{first}{escape(words[:1].upper() + words[1:])}.</p>'


def _online(folder: Path, source: str) -> str:
    return f"{source}/{folder.relative_to(tasks.ENVIRONMENTS.parent).as_posix()}"


def _use(task: Task, source: str) -> str:
    """How to give the task to a model: the commands, or on a published site the place that explains them."""
    name = task.path.name
    unseen = f'<span class="unseen">: {escape(name)}</span>'
    if source:
        where = escape(_online(task.path, source))
        return f'<p class="use"><a href="{where}">See the task on GitHub{unseen}</a></p>'
    run = _command(
        "Have a model attempt it. This uses your own plan, credits or server.",
        f"{doctor.CLI} run {name} --model <model>",
    )
    check = _command("Test the task itself, without a model.", f"{doctor.CLI} check {name}")
    return f"<details><summary>Give it to a model{unseen}</summary>\n{run}{check}</details>"


def _pick(pick: picks.Pick, attempt: PostedRollout) -> str:
    run = escape(pick.run)
    return f"""<article class="pick">
<a href="/attempt/{run}" target="_blank" rel="noopener">
<img src="/moment/{run}" alt="" width="480" height="300" loading="lazy">
<h3>{escape(pick.title)}</h3></a>
<p>{escape(pick.words)}</p>
<p class="result">{escape(replay.attempt_note(attempt.record))}</p>
{_button("watch", "Watch", pick.title, f"/attempt/{pick.run}")}
</article>"""


def _picks(cards: str, source: str) -> str:
    if not cards:
        return ""
    every = "Every attempt, won or lost"
    if source:
        every = f'<a href="{source}/docs/results.md">{every}</a>'
    return f"""<section class="hall" id="start" aria-labelledby="start-here">
<h2 id="start-here">Start with these</h2>
<p>Picked because they are worth watching. {every}, is listed under its task.</p>
<div class="records picks">{cards}</div>
</section>"""


def _record(task: Task, source: str) -> str:
    """The record to beat, and the way to beat it: a link on the site, the command on this machine."""
    file = task.path / "record.toml"
    if not file.exists():
        return ""
    try:
        board = records.load(file)
        entries = board.entries()
        return _holder(task, board, entries[0], source) if entries else ""
    except BAD_DATA:  # One that somebody is still writing hides nothing else.
        return ""


def _holder(task: Task, board: records.Board, best: records.Entry, source: str) -> str:
    number, _, unit = board.said(best.value).partition(" ")
    holder = f"by {escape(best.author)}"
    if best.author in board.programs:
        holder = "Set by a search program of ours. No person has beaten it yet."
    beat = _command("Beat it: this writes a first try.", f"{doctor.CLI} record {board.name}")
    if source:
        beat = _button(
            "beat",
            "Beat it",
            board.title,
            f"{_online(task.path, source)}/README.md#beat-the-record",
            here=True,
        )
    return f"""<article class="record">
<img src="/picture/{escape(task.id)}" alt="" width="480" height="300" loading="lazy">
<h3>{escape(board.title)}</h3>
<p class="number"><b>{escape(number)}</b> {escape(unit)}</p>
<p>{escape(board.goal)}</p>
<p class="holder">{holder}</p>
{beat}
</article>"""


def _hall(cards: str, source: str) -> str:
    if not cards:
        return ""
    needs = " You need the repository on your computer, and no key." if source else ""
    return f"""<section class="hall" id="records" aria-labelledby="hall">
<h2 id="hall">Records to beat</h2>
<p>People, programs and models may all enter. One file in a pull request is an entry, and a test
measures it again.{needs}</p>
<div class="records">{cards}</div>
</section>"""


def _task(task: Task, known: Facts | None, attempts: list[PostedRollout], source: str) -> str:
    name = task.path.name
    return f"""<article class="task" id="{escape(task.id)}">
<img src="/picture/{escape(task.id)}" alt="" width="480" height="300" loading="lazy">
<h4>{escape(task.title)}</h4>
<p class="name">{escape(name)}</p>
{_known(known)}
{_attempts(task, attempts)}
{_use(task, source)}
</article>"""


def _best(attempts: list[PostedRollout]) -> PostedRollout | None:
    """The recorded attempt to show for a game without a film: the first pick, or else one that passed."""
    order = [pick.run for pick in picks.load()]
    good = [a for a in attempts if a.record.has_replay and a.record.verdict.passed]
    picked = sorted((a for a in good if a.record.run_id in order), key=lambda a: order.index(a.record.run_id))
    return next(iter(picked), None) or max(good, key=lambda a: a.record.run_id, default=None)


def _play(game: GameCard) -> str:
    """The button that plays a game, or nothing if it cannot be played from this page."""
    if game.web is not None:
        # The game's page has a way back, so the browser's Back should work too.
        return _button("play", "Play", game.title, game.web, here=True) if game.web else ""
    return _button("play", "Play", game.title, game=game.id) if game.in_browser and not game.fix else ""


def _actions(game: GameCard, attempts: list[PostedRollout]) -> str:
    buttons, note, command = [], "", ""
    if button := _play(game):
        buttons.append(button)
    if game.player:
        buttons.append(_button("watch", "Watch a run", f"of {game.title}", f"/watch/{game.id}"))
        note = game.player.note
        if game.player.learn:
            buttons.append(_button("watch", "Watch it learn", game.title, f"/learn/{game.id}"))
        if game.player.pair:
            buttons.append(_button("watch", "Watch two together", f"in {game.title}", f"/pair/{game.id}"))
    elif best := _best(attempts):
        about = f"of {game.title}"
        buttons.append(_button("watch", "Watch a run", about, f"/attempt/{best.record.run_id}"))
        note = f"{replay.attempt_note(best.record)} ({best.record.task.rpartition('/')[2]})"
    if game.web is not None:
        if not game.web and (game.in_browser or game.in_terminal):
            command = _command("Play it on your own machine.", f"{doctor.CLI} play {game.name}")
    elif game.fix.startswith(doctor.BROKEN):
        command = f'<p class="problem">{escape(game.fix)}</p>'
    elif game.fix and (game.in_browser or game.in_terminal):
        # `doctor` puts what the command needs behind it, in brackets.
        fix, _, needs = game.fix.partition("    (")
        what = f"To play it, run this once ({needs}, then load this page again." if needs else ""
        command = _command(what or "To play it, run this once, then load this page again.", fix)
    elif game.in_terminal and not game.in_browser:
        command = _command("It is played in the terminal.", f"{doctor.CLI} play {game.name}")
    row = f'<div class="buttons">{"".join(buttons)}</div><p class="state" role="status"></p>'
    return row + (f'<p class="note">The run: {escape(note)}</p>' if note else "") + command


def _tile(game: GameCard, attempts: list[PostedRollout]) -> str:
    """What the first screen shows of a game: its picture, and the quickest way in."""
    if button := _play(game):
        pass
    elif game.player:
        button = _button("watch", "Watch a run", f"of {game.title}", f"/watch/{game.id}")
    elif best := _best(attempts):
        button = _button("watch", "Watch a run", f"of {game.title}", f"/attempt/{best.record.run_id}")
    link = f'<a href="#{escape(game.name)}">'
    more = "How agents did" if attempts else "Challenges"
    return f"""<article class="tile front">
{link}<img src="/thumb/{escape(game.id)}" alt="" width="800" height="500">
<strong>{escape(game.short)}</strong></a>
<div class="buttons">{button}{link.replace("<a ", '<a class="button more-of" ')}{more}<span class="unseen">
in {escape(game.title)}</span></a></div><p class="state" role="status"></p>
</article>"""


def _more_levels(game: GameCard, source: str) -> str:
    """The levels that people sent in, for a game that takes them: `community_levels/<xx>/<name>/*.txt`."""
    levels = list(game.home.glob("community_levels/*/*/*.txt"))
    if not levels:
        return ""
    makers = len({level.parent for level in levels})
    count = "1 more level" if len(levels) == 1 else f"{len(levels)} more levels"
    who = f" by {makers} players" if makers > 1 else ""
    yours = "Yours can be next: see <code>community_levels</code>."
    if source:
        folder = f"{_online(game.home, source)}/community_levels"
        yours = f'<a href="{escape(folder)}">Design the next one</a>.'
    return f'<p class="note"><b>{count}{who}</b> to play. {yours}</p>'


def _untried(attempts: list[PostedRollout], count: int, source: str) -> str:
    """One invitation for a game's tasks that have no posted attempt."""
    left = count - len({attempt.record.task for attempt in attempts})
    if not left:
        return ""
    which = "it" if count == 1 else f"these {count}" if left == count else f"{left} of these {count}"
    yours = "Yours can be the first: open “Give it to a model” below a task."
    if source:
        yours = f'<a href="{source}/docs/models.md">Yours can be the first</a>.'
    return f'<p class="none">No attempt at {which} is posted yet. {yours}</p>'


def _game(game: GameCard, attempts: list[PostedRollout], cards: list[str], source: str) -> str:
    count = len(cards)
    heading = "1 task" if count == 1 else f"{count} tasks"
    invitation = _untried(attempts, count, source)
    below = f'<h3>{heading}</h3>{invitation}<div class="tasks">{"".join(cards[:SHOWN])}</div>'
    if not cards:
        below = "<p>It has no tasks yet.</p>"
    if count > SHOWN:
        more = "1 more task" if count == SHOWN + 1 else f"{count - SHOWN} more tasks"
        rest = "".join(cards[SHOWN:])
        below += f'<details class="more"><summary>{more}</summary><div class="tasks">{rest}</div></details>'
    return f"""<section class="game" id="{escape(game.name)}" aria-labelledby="{escape(game.name)}-title">
<div class="front">
<img class="poster" src="/poster/{escape(game.id)}" alt="" width="800" height="500">
<h2 id="{escape(game.name)}-title">{escape(game.title)}</h2>
<p>{escape(game.about)}</p>
{_more_levels(game, source)}{_actions(game, attempts)}
</div>
<div class="below">{below}</div>
</section>"""


class Gallery:
    """What the page shows now. Read again each time the page is loaded, so that new games appear."""

    def __init__(self) -> None:
        self.games = {game.id: game for game in games()}
        self.problem = ""
        self.last_tile = ""  # What follows the games on the first screen
        self.source = ""  # On a published site: where the repository's files can be read
        self.attempts: dict[str, PostedRollout] = {}
        self.own: dict[str, Path] = {}  # the reader's attempts that the ladder shows, by run
        self.picks: dict[str, picks.Pick] = {}
        self.first: frozenset[str] | None = None
        try:
            self.catalog = catalog = load_catalog()
        except (UsageError, *BAD_DATA) as error:
            self.catalog = Catalog((), (), ())
            self.tasks: dict[str, Task] = {}
            self.problem = f"The tasks could not be read: {error}"
            return
        self.tasks = {task.id: task for task in catalog.tasks}
        self.attempts = {attempt.record.run_id: attempt for attempt in catalog.rollouts}
        self.picks = picks.among(self.attempts)

    def of(self, task: Task) -> list[PostedRollout]:
        return [a for a in self.attempts.values() if a.record.task == task.id]

    def known(self, task: Task) -> Facts | None:
        """None if a list of tasks names one that is not there. The page is still worth showing then."""
        try:
            if self.first is None:
                self.first = starters()
            return facts(task, self.catalog, self.first)
        except (UsageError, *BAD_DATA):
            return None

    def ladder(self) -> JsonObject:
        """What the ladder shows, with links into this server."""
        told = ladder.told(self.catalog)
        steps = [self.tasks[step["id"]] for step in told["steps"]]
        self.own = {
            one.record.run_id: one.folder
            for mine in ladder.own_attempts(steps).values()
            for one in mine
            if one.watchable
        }
        for step, task in zip(told["steps"], steps, strict=True):
            step["picture"] = f"/picture/{task.id}"
            step["moving"] = f"/moving/{task.id}" if moving(task) else ""
            for one in step["own"]:
                one["href"] = f"/own/{one['run']}" if one["run"] in self.own else ""
        told["watch"] = "/watch/playglutamate/deeproot"
        return told

    def html(self) -> str:
        sections, tiles, held = [], [], []
        for game in self.games.values():
            mine = [task for task in self.tasks.values() if task.id.rpartition("/")[0] == game.id]
            attempts = [attempt for task in mine for attempt in self.of(task)]
            known = {task.id: self.known(task) for task in mine}
            # The good first tasks lead, and the rest keeps its order.
            mine.sort(key=lambda task: not ((it := known[task.id]) and it.starter))
            cards = [_task(task, known[task.id], self.of(task), self.source) for task in mine]
            sections.append(_game(game, attempts, cards, self.source))
            tiles.append(_tile(game, attempts))
            held += [_record(task, self.source) for task in mine]
        first = "".join(_pick(pick, self.attempts[run]) for run, pick in self.picks.items())
        problem = f'<p class="problem" role="alert">{escape(self.problem)}</p>' if self.problem else ""
        template = (HERE / "index.html").read_text(encoding="utf-8")
        return template.replace("<!--TILES-->", "".join(tiles) + self.last_tile).replace(
            "<!--GAMES-->",
            problem + _picks(first, self.source) + _hall("".join(held), self.source) + "".join(sections),
        )


# --- games that run ---


@dataclass(slots=True)
class Running:
    process: subprocess.Popen[bytes]
    port: int
    errors: IO[bytes]


class Table:
    """The games started from the page, one of each. They end with this server."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._running: dict[str, Running] = {}

    def start(self, game: GameCard) -> str:
        with self._lock:
            running = self._running.get(game.id)
            if running is None or running.process.poll() is not None:
                running = self._running[game.id] = self._launch(game)
            return f"http://{HOST}:{running.port}/"

    def _launch(self, game: GameCard) -> Running:
        problem = ""
        # Not the usual port of `play`, which two galleries would both want. Who listens there must be ours.
        for _ in range(TRIES):
            port = any_port()
            if play.listening(port):
                continue
            errors = tempfile.TemporaryFile()
            command = [sys.executable, "-m", "core.cli", "play", game.name, "--no-open", "--port", str(port)]
            process = subprocess.Popen(command, cwd=tasks.REPO, stdout=subprocess.DEVNULL, stderr=errors)
            if _starts(process, port):
                return Running(process, port, errors)
            _end(process)
            errors.seek(0)
            problem = errors.read().decode(errors="replace").strip().split("\n")[-1]
            errors.close()
        raise InfraError(f"{game.title} did not start. {problem}".strip())

    def close(self) -> None:
        with self._lock:
            for running in self._running.values():
                running.process.terminate()
            for running in self._running.values():
                _end(running.process)
                running.errors.close()
            self._running.clear()


def any_port() -> int:
    """One that the system says is free, and different nearly every time."""
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return int(probe.getsockname()[1])


def _starts(process: subprocess.Popen[bytes], port: int) -> bool:
    """Waits until the game listens. False if it ends or takes too long."""
    deadline = time.monotonic() + START_SEC
    while time.monotonic() < deadline and process.poll() is None:
        if play.listening(port):
            return True
        time.sleep(0.05)
    return False


def _end(process: subprocess.Popen[bytes]) -> None:
    process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


# --- the server ---


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two programs share a port

    def __init__(self, port: int) -> None:
        super().__init__((HOST, port), Handler)
        self.hosts = {f"{name}:{self.server_port}" for name in (HOST, "localhost")}
        self.table = Table()
        self.gallery = Gallery()

    def server_close(self) -> None:
        self.table.close()
        super().server_close()


class Handler(BaseHTTPRequestHandler):
    server: Server
    timeout = 10

    def do_GET(self) -> None:
        if not self._is_local():
            return
        path = unquote(urlsplit(self.path).path)
        if path == "/":
            self.server.gallery = Gallery()
            self._send(HTTPStatus.OK, "text/html; charset=utf-8", self.server.gallery.html().encode())
        elif path in STATIC:
            self._send(HTTPStatus.OK, STATIC[path], (HERE / path[1:]).read_bytes())
        elif path == "/ladder":
            self._ladder()
        elif path == "/ready":
            self._ready()
        elif path in LADDER_FILES:
            self._send(HTTPStatus.OK, LADDER_FILES[path], (ladder.HERE / path[1:]).read_bytes())
        else:
            self._find(path)

    def _ladder(self) -> None:
        self.server.gallery = shown = Gallery()
        try:
            page = ladder.page(shown.ladder())
        except (UsageError, *BAD_DATA) as error:
            self._refuse(HTTPStatus.INTERNAL_SERVER_ERROR, f"This cannot be shown: {error}")
            return
        self._send(HTTPStatus.OK, "text/html; charset=utf-8", page.encode())

    def _ready(self) -> None:
        """Asked by the page once it is there, since Docker can take its time to answer."""
        [need] = doctor.NEEDS["check"]()
        answer = {"ok": need.ok, "detail": need.detail, "fix": need.fix.partition("    ")[0]}
        self._send(HTTPStatus.OK, "application/json", json.dumps(answer).encode())

    def _find(self, path: str) -> None:
        """Names are only ever looked up among what the page shows, never used as a path."""
        what, _, name = path[1:].partition("/")
        shown = self.server.gallery
        game, task, attempt = shown.games.get(name), shown.tasks.get(name), shown.attempts.get(name)
        if what == "poster" and game:
            self._picture(poster(game))
        elif what == "thumb" and game:
            self._picture(thumb(game))
        elif what == "picture" and task:
            self._picture(picture(task, shown.of(task)))
        elif what == "moving" and task and (clip := moving(task)):
            self._picture(clip)
        elif what == "watch" and game and (player := game.player):
            self._page(lambda: player.page(player.first))
        elif what == "learn" and game and game.player and game.player.learn:
            self._page(game.player.learn_page)
        elif what == "pair" and game and game.player and game.player.pair:
            self._page(game.player.pair_page)
        elif what == "attempt" and attempt:
            self._page(lambda: replay.replay_page(attempt.path))
        elif what == "own" and name in shown.own:
            self._page(lambda: replay.replay_page(shown.own[name]))
        elif what == "moment" and attempt and (pick := shown.picks.get(name)):
            self._picture(pick.picture(attempt))
        elif what == "card" and attempt and attempt.record.has_replay:
            self._card(attempt)
        else:
            self._refuse(HTTPStatus.NOT_FOUND, "There is nothing here.")

    def do_POST(self) -> None:
        self.close_connection = True  # A body that is too long is left unread.
        # Read first, whatever the answer. Windows drops the answer if a body is still coming when we hang up.
        stated = self.headers.get("Content-Length", "")
        length = int(stated) if stated.isdecimal() else 0
        body = self.rfile.read(min(length, MAX_BODY))
        if not self._is_local():
            return
        try:
            game = self.server.gallery.games.get(str(self._json(body, length).get("game")))
        except ValueError as error:
            self._refuse(HTTPStatus.BAD_REQUEST, str(error))
            return
        if self.path != "/play" or game is None or not game.in_browser or game.fix:
            self._refuse(HTTPStatus.NOT_FOUND, "There is no such game to play.")
            return
        try:
            answer = {"url": self.server.table.start(game)}
        except InfraError as error:
            self._refuse(HTTPStatus.INTERNAL_SERVER_ERROR, str(error))
            return
        self._send(HTTPStatus.OK, "application/json", json.dumps(answer).encode())

    def _is_local(self) -> bool:
        """Refuse other sites' pages, including ones whose domain was pointed at this machine."""
        origin = self.headers.get("Origin")
        local = self.headers.get("Host") in self.server.hosts
        if local and (origin is None or origin in {f"http://{host}" for host in self.server.hosts}):
            return True
        self._refuse(HTTPStatus.FORBIDDEN, "Only this machine's own page may use this server.")
        return False

    def _json(self, body: bytes, length: int) -> JsonObject:
        if self.headers.get("Content-Type") != "application/json":
            raise ValueError("expected JSON")
        if not 0 < length <= MAX_BODY:
            raise ValueError(f"expected a JSON body of at most {MAX_BODY} bytes")
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data

    def _picture(self, data: bytes) -> None:
        self._send(HTTPStatus.OK, kind_of(data), data)

    def _card(self, attempt: PostedRollout) -> None:
        try:
            data = cards.default_card(attempt.path)
        except (*BAD_DATA, UnavailableError, NotImplementedError) as error:
            self._refuse(HTTPStatus.INTERNAL_SERVER_ERROR, f"This cannot be drawn: {error}")
            return
        self._picture(data)

    def _page(self, build: Callable[[], str]) -> None:
        try:
            html = build()
        except (*BAD_DATA, UsageError, UnavailableError, subprocess.SubprocessError) as error:
            self._refuse(HTTPStatus.INTERNAL_SERVER_ERROR, f"This cannot be shown: {error}")
            return
        self._send(HTTPStatus.OK, "text/html; charset=utf-8", html.encode(), SEALED)

    def _refuse(self, status: HTTPStatus, why: str) -> None:
        self._send(status, "text/plain; charset=utf-8", why.encode())

    def _send(self, status: HTTPStatus, kind: str, body: bytes, policy: str = POLICY) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Requests for one local page are not worth printing."""


def cmd_gallery(args: argparse.Namespace) -> bool:
    return serve(args)


def serve(args: argparse.Namespace, first: str = "") -> bool:
    """`first` is the page to open, without its slash."""
    try:
        server = Server(args.port)
    except (OSError, OverflowError) as error:
        why = getattr(error, "strerror", None) or "it must be from 0 to 65535"
        raise UsageError(f"cannot use port {args.port}: {why}. Try another with --port") from error

    def stop(*_: object) -> None:
        # `uv run` passes signals on, so each may come twice. The second must not cut the tidying short.
        for number in (signal.SIGINT, signal.SIGTERM):
            signal.signal(number, signal.SIG_IGN)
        raise KeyboardInterrupt

    # Without this, a plain `kill` would leave the started games running.
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, stop)
    with server:
        url = f"http://{HOST}:{server.server_port}/{first}"
        print(f"{url}  (Ctrl+C stops it, and every game started from it)", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    gallery = commands.add_parser("gallery", help="see every game on one page, and start it from there")
    gallery.add_argument("--port", type=int, default=0, help="default: any free port")
    gallery.add_argument("--no-open", action="store_true", help="do not open a browser")
    gallery.set_defaults(run=cmd_gallery)
