"""`playtester play`: play a game yourself, or with a script, with the same view and actions as an agent.

Type one action on each line, with its arguments in the order that `help` shows, or by name:

    move up              move direction=up              press space+right 0.5              click 320 200

Between actions: `look` shows the game again, `reset` starts again (`reset 7` with a seed), `help` lists the
actions, `quit` ends. Actions after the command are played one after the other, which is a quick test of an
adapter:

    playtester play "move up" "wait 1" --pictures shots
"""

from __future__ import annotations

import argparse
import json
import shlex
import sys
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from playtester.errors import PlaytesterError
from playtester.game import Action, Game, GameCrashed, GameHung, Observation, UnknownAction
from playtester.games import open_game, own_folder
from playtester.settings import load_settings

if TYPE_CHECKING:
    from playtester.commands import Commands

OWN_WORDS = {
    "look": "show the game again",
    "reset": "start again; a number is a seed",
    "help": "",
    "quit": "end",
}


class Misread(ValueError):
    """A line that is no action. The message says how to write it."""


def usage(action: Action) -> str:
    """Such as `click <x> <y> [button: left|right|middle]`."""
    words = [action.name]
    required = action.arguments.get("required", ())
    for name, schema in action.arguments.get("properties", {}).items():
        choices = "|".join(map(str, schema.get("enum", ())))
        if name in required:
            words.append(f"<{choices or name}>")
        else:
            words.append(f"[{name}: {choices}]" if choices else f"[{name}]")
    return " ".join(words)


def read_line(line: str, actions: Sequence[Action]) -> tuple[str, dict[str, Any]]:
    """An action and its arguments from what a person typed.

    An unknown name is left for the game to refuse.
    """
    name, _, rest = line.strip().partition(" ")
    rest = rest.strip()
    if rest.startswith("{"):
        try:
            arguments = json.loads(rest)
        except json.JSONDecodeError as error:
            raise Misread(f"This is not valid JSON: {error}.") from None
        return name, arguments
    try:
        words = shlex.split(rest)
    except ValueError:
        raise Misread("A quotation mark is missing.") from None
    action = next((action for action in actions if action.name == name), None)
    if action is None:
        return name, {}
    schemas: Mapping[str, Mapping[str, Any]] = action.arguments.get("properties", {})
    if len(schemas) == 1 and len(words) > 1 and next(iter(schemas.values())).get("type") == "string":
        # a sentence needs no quotation marks
        return name, {next(iter(schemas)): rest}
    arguments = {}
    for word in words:
        key, equals, value = word.partition("=")
        if not equals or key not in schemas:
            key, value = next((one for one in schemas if one not in arguments), ""), word
        if not key:
            raise Misread(f"Too many words. Write: {usage(action)}")
        arguments[key] = _value(value, schemas[key], action)
    return name, arguments


def _value(word: str, schema: Mapping[str, Any], action: Action) -> Any:
    try:
        match schema.get("type"):
            case "integer":
                return int(word)
            case "number":
                return float(word)
            case "boolean":
                return {"true": True, "yes": True, "false": False, "no": False}[word.lower()]
            case "array":
                if word.startswith("["):
                    return json.loads(word)
                items = schema.get("items", {})
                parts = [word] if word in ("+", ",") else word.replace("+", ",").split(",")
                return [_value(part, items, action) for part in parts]
            case "object":
                return json.loads(word)
    except (ValueError, KeyError):
        raise Misread(f"`{word}` does not fit. Write: {usage(action)}") from None
    return word


class _Player:
    def __init__(self, game: Game, args: argparse.Namespace, pictures: Path | None) -> None:
        self._game = game
        self._args = args
        self._pictures = pictures
        self._shots = 0
        self._player = args.player or (game.info.players[0] if game.info.players else None)
        if args.player and args.player not in game.info.players:
            names = ", ".join(game.info.players) or "one, without a name"
            raise PlaytesterError(f"there is no player `{args.player}`", f"The players are: {names}.")

    def begin(self, seed: int | None) -> None:
        self._show("reset", self._game.reset(seed, screenshot=self._pictures is not None))

    def do(self, line: str) -> bool:
        """False if the person wants to stop."""
        word, _, rest = line.strip().partition(" ")
        shot = self._pictures is not None
        real = {action.name for action in self._game.actions(self._player)}
        if word in OWN_WORDS and word not in real:
            if word == "quit":
                return False
            if word == "help":
                self.help()
            elif word == "look":
                self._show(line, self._game.observe(player=self._player, screenshot=shot))
            elif rest and not rest.strip().isdecimal():
                raise Misread("Write `reset`, or a seed too: `reset 7`.")
            else:
                self.begin(int(rest) if rest else None)
            return True
        name, arguments = read_line(line, self._game.actions(self._player))
        self._show(line, self._game.act(name, arguments, player=self._player, screenshot=shot))
        return True

    def help(self) -> None:
        for action in self._game.actions(self._player):
            print(f"  {usage(action)}" + (f"\n      {action.description}" if action.description else ""))
        print("  " + ", ".join(word + (f" ({what})" if what else "") for word, what in OWN_WORDS.items()))

    def _show(self, line: str, seen: Observation) -> None:
        file = self._keep(seen)
        if self._args.json:
            print(
                json.dumps(as_json(line, seen, file, state=self._args.state), ensure_ascii=False), flush=True
            )
            return
        if not seen.ok:
            print(f"Not possible: {seen.error}", flush=True)
            return
        print(*(f"* {event}" for event in seen.events), sep="\n", end="\n" if seen.events else "")
        if seen.text:
            print(seen.text)
        if file:
            print(f"[picture: {file}]")
        if self._args.state and seen.state is not None:
            print(f"[state: {json.dumps(seen.state, ensure_ascii=False)}]")
        for problem in seen.problems:
            print(f"[the game reports an error: {problem}]")
        if seen.ended:
            print({"won": "You won.", "lost": "You lost.", "over": "The game is over."}[seen.status])
        sys.stdout.flush()

    def _keep(self, seen: Observation) -> Path | None:
        if self._pictures is None or seen.screenshot is None:
            return None
        self._pictures.mkdir(parents=True, exist_ok=True)
        ending = "jpg" if seen.media_type == "image/jpeg" else "png"
        file = self._pictures / f"{self._shots:04d}.{ending}"
        self._shots += 1
        file.write_bytes(seen.screenshot)
        return file


def as_json(line: str, seen: Observation, picture: Path | None, *, state: bool) -> dict[str, Any]:
    """What a script needs, without empty fields."""
    fields: dict[str, Any] = {
        "action": line,
        "ok": seen.ok,
        "status": str(seen.status),
        "error": seen.error,
        "text": seen.text,
        "events": list(seen.events),
        "picture": str(picture) if picture else "",
        "problems": list(seen.problems),
        "time": seen.time,
        "state": seen.state if state else None,
    }
    return {name: value for name, value in fields.items() if value not in ("", [], None)}


def _typed(*, prompt: bool) -> Iterator[str]:
    """Lines from a person, or from a file or another program."""
    if not prompt:
        yield from (line.strip() for line in sys.stdin)
        return
    try:
        import readline  # noqa: F401 - gives input() a history, where there is one
    except ImportError:
        pass
    while True:
        try:
            yield input("> ").strip()
        except EOFError:
            print()
            return


def play(args: argparse.Namespace) -> int:
    settings = load_settings(args.settings)
    if args.goal:
        settings, text, name = settings.for_goal(args.goal)
        if not name:
            raise PlaytesterError(f"There is no goal `{args.goal}` in playtester.toml.")
        if text:
            print(f"Your goal: {text}", file=sys.stderr)
    at_terminal = not args.actions and sys.stdin.isatty()
    pictures = args.pictures
    if pictures is None and at_terminal:
        pictures = own_folder(settings.root) / "play"
    with open_game(settings, listen=args.listen, notice=lambda text: print(text, file=sys.stderr)) as game:
        player = _Player(game, args, pictures if "screenshot" in game.info.can else None)
        if at_terminal:
            print(f"{game.info.name}. {game.info.about}\n")
            player.help()
            print()
        player.begin(args.seed)
        lines = iter(args.actions) if args.actions else _typed(prompt=at_terminal)
        for line in lines:
            if not line or line.startswith("#"):
                continue
            try:
                if not player.do(line):
                    break
            except (Misread, UnknownAction) as error:
                if not at_terminal:
                    raise PlaytesterError(f"`{line}`: {error}") from error
                print(error)
            except (GameCrashed, GameHung) as error:
                print(f"{error.message}\n{error.log}".rstrip())
                if not at_terminal:
                    return 1
                print("`reset` starts it again.")
    return 0


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "play",
        help="play your game yourself, from the terminal",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "actions", nargs="*", metavar="ACTION", help='such as "move up". Without any, you type them'
    )
    parser.add_argument("--seed", type=int, help="for a game that uses one")
    parser.add_argument("--player", metavar="NAME", help="who you are, in a game with several players")
    parser.add_argument("--pictures", type=Path, metavar="FOLDER", help="keep a picture after each action")
    parser.add_argument("--json", action="store_true", help="print one line of JSON for each action")
    parser.add_argument("--state", action="store_true", help="also show what agents never see")
    parser.add_argument(
        "--listen", action="store_true", help="wait for a game that you start by hand, in an editor"
    )
    parser.add_argument("--goal", metavar="NAME", help="start where this goal of playtester.toml starts")
    parser.add_argument("--settings", metavar="FILE", help="another playtester.toml than the one here")
    parser.set_defaults(run=play)
