"""`playtester doctor`: says whether an agent can play this game here, and if not, how to mend it.

The first line is `ready` or `not ready`. It looks at everything that the game needs, and if nothing is
missing, it starts the game and tries one action. It changes nothing.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import traceback
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from playtester import plugins
from playtester.checks import Need, Place
from playtester.errors import PlaytesterError

if TYPE_CHECKING:
    from playtester.commands import Commands
    from playtester.containers import Box
    from playtester.game import Action, Game
    from playtester.settings import Settings

CHECKS = "playtester.checks"
GAME = "The game"
# Harmless in every game, and needs nothing to be known about it.
QUIET = "wait"


def look(folder: Path) -> Place:
    from playtester.settings import find_settings, load_settings

    try:
        return Place(folder, load_settings(find_settings(folder) or folder))
    except PlaytesterError as error:
        return Place(folder, None, error.message, error.fix or "correct playtester.toml")


def examine(place: Place) -> list[tuple[str, list[Need]]]:
    groups: list[tuple[str, list[Need]]] = []
    for check in plugins.load_all(CHECKS):
        try:
            needs = check.needs(place)
        except PlaytesterError as error:
            needs = [Need(check.TITLE, ok=False, detail=error.message, fix=error.fix)]
        except Exception as error:  # noqa: BLE001 - one broken check must not hide what the others found
            if os.environ.get("PLAYTESTER_DEBUG"):
                traceback.print_exc()
            detail = f"could not be looked at: {type(error).__name__}: {error}"
            needs = [Need(check.TITLE, ok=False, detail=detail, optional=True)]
        if needs:
            groups.append((check.TITLE, needs))
    return groups


def _simplest(actions: tuple[Action, ...]) -> tuple[str, dict[str, object]] | None:
    """An action that can be tried without knowing the game: one that needs no argument, or a short wait."""
    names = {action.name: action for action in actions}
    if QUIET in names and "seconds" in names[QUIET].arguments.get("properties", {}):
        return QUIET, {"seconds": 0.1}
    free = [action.name for action in actions if not action.arguments.get("required")]
    return (free[0], {}) if free else None


def _play_a_little(game: Game) -> Need:
    first = game.reset()
    # in a game for several, whoever may begin
    player = next(iter(first.turn or game.info.players), None)
    seen = game.observe(player=player, screenshot="screenshot" in game.info.can)
    actions = game.actions(player)
    if not actions:
        fix = "name at least one action, as the adapter's README.md shows"
        return Need(GAME, ok=False, detail=f"{game.info.name} starts, but offers no action", fix=fix)
    if not seen.text and seen.screenshot is None:
        fix = "let the game send a text or a picture"
        return Need(GAME, ok=False, detail=f"{game.info.name} starts, but shows a player nothing", fix=fix)
    trial = _simplest(actions)
    if trial is None:
        return Need(GAME, ok=True, detail=f"{game.info.name} starts, and offers {len(actions)} actions")
    game.act(*trial, player=player)  # A refusal is an answer too.
    return Need(GAME, ok=True, detail=f"{game.info.name} starts, and answers to `{trial[0]}`")


@contextmanager
def _with_its_server(settings: Settings | None) -> Iterator[tuple[Settings | None, Box | None]]:
    """The server of an online game, if it has one, and what starts the program of its first player."""
    if settings is None or not settings.game.server:
        yield settings, None
        return
    from playtester.games import open_server

    name = next(iter(settings.game.players), "player 1")
    env = {**settings.game.env, "PLAYTESTER_PLAYER": name, "PLAYTESTER_SEAT": "1"}
    server = open_server(settings, _notice)
    try:
        # `prepare` has run for the server.
        yield replace(settings, game=replace(settings.game, env=env, prepare=())), server
    finally:
        server.close()


def start_game(place: Place) -> Need:
    from playtester.games import open_game

    started = time.monotonic()
    try:
        with _with_its_server(place.settings) as (settings, server):
            with open_game(settings, notice=_notice, beside=server) as game:
                need = _play_a_little(game)
    except PlaytesterError as error:
        log = str(getattr(error, "log", "") or "").strip()
        detail = error.message + (f"\n{log}" if log else "")
        return Need(GAME, ok=False, detail=detail, fix=error.fix)
    took = time.monotonic() - started
    return Need(need.name, need.ok, f"{need.detail} ({took:.1f} s)", need.fix, need.optional)


def players_of(place: Place) -> tuple[str, ...]:
    """Only a game with a server says it in its settings."""
    return place.settings.game.players if place.settings is not None else ()


def missing(needs: list[Need]) -> list[Need]:
    return [need for need in needs if not need.ok and not need.optional]


def lines(need: Need) -> Iterator[str]:
    mark = "ok     " if need.ok else "note   " if need.optional else "MISSING"
    first, *more = need.detail.splitlines() or [""]
    yield f"  {mark} {need.name}" + (f": {first}" if first else "")
    yield from (f"            {line}" for line in more)
    if not need.ok and need.fix:
        yield f"          fix: {need.fix}"


def _notice(text: str) -> None:
    """Not on standard output, where the first line is the answer."""
    print(text, file=sys.stderr, flush=True)


def doctor(args: argparse.Namespace) -> int:
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        raise PlaytesterError(f"There is no folder {folder}.")
    place = look(folder)
    groups = examine(place)
    gaps = [need for _, needs in groups for need in missing(needs)]
    started = not gaps and not args.no_start
    if started:
        groups.append(("Trying it", [start_game(place)]))
        gaps = missing(groups[-1][1])
    several = players_of(place)
    if gaps:
        print(f"not ready: {gaps[0].name if len(gaps) == 1 else f'{len(gaps)} things are missing'}")
    else:
        print("ready" if started else "ready, but the game was not started")
    for title, needs in groups:
        print(f"\n{title}")
        print("\n".join(line for need in needs for line in lines(need)))
    if gaps:
        print("\nMend what is MISSING, then run this again: playtester doctor")
        return 1
    flag = " --mode co-op" if several else ""
    print(f"\nNext: playtester run --agent random{flag}    (random buttons: no account, no cost)")
    if several:
        print(f"It is a game for {', '.join(several)}. If they play against each other: --mode multi")
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "doctor",
        help="say what is missing, and how to fix it",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("folder", nargs="?", default=".", help="where playtester.toml is (default: here)")
    parser.add_argument("--no-start", action="store_true", help="do not start the game")
    parser.set_defaults(run=doctor)
