"""`open_game`: from settings, a path or a Python object to a running `Game`."""

from __future__ import annotations

import contextlib
import importlib
import json
import os
import shlex
import shutil
import socket
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from playtester import engines
from playtester.adapters.python.plain import as_game
from playtester.adapters.python.playtester_adapter import Host, where
from playtester.containers import Box, Limits, ProgramNotStartedError, open_box
from playtester.errors import PlaytesterError
from playtester.game import Game, GameNotStarted
from playtester.session import ProtocolGame, Running, Start
from playtester.settings import Settings, load_settings
from playtester.wire import ConnectionLost, Listener

PREPARE_SECONDS = 1800
QUIET_SERVER_SECONDS = 3
LISTEN_SECONDS = 600
OWN_FOLDER = ".playtester"

Notice = Callable[[str], None]


def silent(text: str) -> None:
    """For a caller who does not ask for news."""


def open_game(
    source: Settings | str | Path | object | None = None,
    *,
    listen: bool = False,
    notice: Notice = silent,
    beside: Box | None = None,
) -> Game:
    """Start a game and wait until it can be played.

    `source` is nothing for the playtester.toml here, a path to one, settings that are already read, or a
    Python object or class with `actions`, `act` and `observe`. With `listen`, a person starts the game by
    hand, in an editor for example. `notice` gets a line whenever something takes long. `beside` is the box of
    the server that this game connects to.
    """
    if source is None or isinstance(source, str | Path):
        source = load_settings(source)
    if not isinstance(source, Settings):
        return ProtocolGame(_start_object(source))
    game = source.game
    listen = listen or game.by_hand
    if game.server and beside is None and not listen:
        from playtester.together import open_seats

        names = " and ".join(game.players) or "several players"
        notice(f"A game for {names}. One of them plays alone now; all of them with --mode co-op or multi.")
        return open_seats(source, 1, notice=notice)[0]
    start = start_of(source, listen=listen, notice=notice, beside=beside)
    return ProtocolGame(
        start, answer_seconds=game.answer_seconds, seed=game.seed, name=game.name, about=game.about
    )


def start_of(
    settings: Settings,
    *,
    listen: bool = False,
    notice: Notice = silent,
    beside: Box | None = None,
) -> Start:
    """What starts this game each time that it is called. Runs `prepare` now."""
    if listen or settings.game.by_hand:
        return _start_by_hand(settings, notice)
    if settings.game.how == "python" and not settings.game.env:
        return _start_object(find_object(settings))
    settings = as_program(settings)  # An object in this process would share our own environment.
    if settings.game.prepare:
        prepare(settings, notice)
    return _start_program(settings, notice, beside)


def open_server(settings: Settings, notice: Notice) -> Box:
    """Start `server`, which the programs of all players connect to. Runs `prepare` for all of them."""
    if settings.game.prepare:
        prepare(settings, notice)
    notice("Starting the server of the game.")
    box = _open_game_box(
        command_words(settings.game.server), settings, settings.game.env, None, notice, serves=True
    )
    port = urlsplit(settings.game.url).port if "://" in settings.game.url else None
    end = time.monotonic() + (settings.game.start_seconds if port else QUIET_SERVER_SECONDS)
    # It is ready when its page answers, or when it says something, or after a moment.
    while (
        box.exit_code is None and time.monotonic() < end and not (_answers(box, port) if port else box.log())
    ):
        time.sleep(0.1)
    if box.exit_code is not None:
        log, code = box.log(), box.exit_code
        box.close()
        raise GameNotStarted(
            f"The server ended with exit code {code}.", "Run it by hand.", log=log, exit_code=code
        )
    return box


def _answers(box: Box, port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", box.port(port)), timeout=2) as connection:
            connection.sendall(b"GET / HTTP/1.0\r\n\r\n")
            return bool(connection.recv(1))
    except OSError:
        return False


class ObjectLink:
    """An object in this process, asked with the same messages as a program."""

    def __init__(self, game: Any) -> None:
        self._host = Host(game)
        self.hello = _as_json(self._host.hello())

    def ask(self, request: Mapping[str, Any], seconds: float) -> dict[str, Any]:
        try:
            answer: dict[str, Any] = _as_json(self._host.answer(_as_json(request)))
            return answer
        except Exception as error:
            raise ConnectionLost(f"The game's code failed:\n{where(error)}") from error

    def close(self) -> None:
        pass


def _as_json(message: Any) -> Any:
    # so that a tuple or a key that is no text behaves here as it does over a socket
    return json.loads(json.dumps(message))


def _start_object(source: object) -> Start:
    def start(seed: int | None = None) -> Running:
        try:
            game = as_game(source)
        except PlaytesterError:
            raise
        except Exception as error:
            raise _code_failed(error) from error
        return Running(ObjectLink(game))

    return start


def _code_failed(error: Exception) -> GameNotStarted:
    """An error in the game's own code, with the lines that lead to it."""
    return GameNotStarted(f"The game's code failed:\n{where(error)}", "Mend that line, then try again.")


def as_program(settings: Settings) -> Settings:
    """A game in Python as a program of its own, with its own environment and modules."""
    game = settings.game
    if game.how != "python":
        return settings
    package = str(Path(__file__).resolve().parents[1])
    path = [package, game.env.get("PYTHONPATH") or os.environ.get("PYTHONPATH", "")]
    alone = replace(
        game,
        python="",
        way="adapter",
        command=(sys.executable, "-m", "playtester.adapters.python", game.python),
        env={**game.env, "PYTHONPATH": os.pathsep.join(filter(None, path))},
    )
    return replace(settings, game=alone)


def find_object(settings: Settings) -> object:
    module, _, name = settings.game.python.partition(":")
    folder = str(settings.folder)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        found: object = importlib.import_module(module)
        # without a name, the module itself is the game
        for part in name.split(".") if name else ():
            found = getattr(found, part)
    except ModuleNotFoundError as error:
        raise GameNotStarted(
            f"There is no Python module `{error.name}`.",
            "It must be next to playtester.toml or in `folder`, and what it imports must be installed.",
        ) from error
    except AttributeError as error:
        if getattr(error, "obj", None) is None or error.name not in name.split("."):
            raise _code_failed(error) from error
        raise GameNotStarted(f"{module} has no `{name}`.", "Correct `python` in playtester.toml.") from error
    except Exception as error:
        raise _code_failed(error) from error
    return found


def prepare(settings: Settings, notice: Notice) -> None:
    """On this machine, also for a game that then runs in a container: that is where the tools are."""
    notice("Preparing the game. The first time this can take minutes.")
    words, limits = command_words(settings.game.prepare), Limits(seconds=PREPARE_SECONDS + 60)
    box = _open(words, settings, dict(settings.game.env), isolation="none", screen="", limits=limits)
    try:
        code = box.wait(PREPARE_SECONDS)
        if code != 0:
            how = (
                f"ended with exit code {code}"
                if code is not None
                else f"was not done in {PREPARE_SECONDS} seconds"
            )
            raise GameNotStarted(
                f"The `prepare` command {how}.", "Run it by hand to see why.", log=box.log(), exit_code=code
            )
    finally:
        box.close()


def command_words(command: str | Sequence[str]) -> list[str]:
    """A command as a list. Backslashes stay as they are on Windows, where paths have them."""
    if not isinstance(command, str):
        words = list(command)
    else:
        words = [word.strip('"') for word in shlex.split(command, posix=os.name != "nt")]
    if words and words[0] in ("python", "python3") and not _is_a_tool():
        # the Python that runs us, so that a game finds the same packages. In a container it is the one there
        words[0] = sys.executable
    return words


def _is_a_tool() -> bool:
    """Whether `uv tool`, `uvx` or `pipx` runs us, in an environment that has nothing of the game."""
    home = Path(sys.prefix)
    receipts = ("uv-receipt.toml", "pipx_metadata.json")
    return any((home / one).exists() for one in receipts) or "archive-v0" in home.parts


def _open_game_box(
    command: Sequence[str],
    settings: Settings,
    env: Mapping[str, str],
    address: str | None,
    notice: Notice,
    beside: Box | None = None,
    *,
    serves: bool = False,
) -> Box:
    game, container = settings.game, settings.container
    # the screen driver makes a screen of its own, and so do some engines
    own_screen = game.how == "screen" or _of_engine(settings, "OWN_SCREEN")
    screen = "" if own_screen else settings.screen.size
    if screen and container.use == "none" and sys.platform == "linux" and shutil.which("Xvfb") is None:
        screen = ""
    limits = Limits(
        memory=container.memory,
        cpus=container.cpus,
        seconds=container.seconds,
        network=container.network,
    )
    return _open(
        command,
        settings,
        env,
        address=address,
        beside=beside,
        isolation=container.use,
        image=container.image or ("browser" if game.url else "screen"),
        dockerfile=settings.root / container.dockerfile if container.dockerfile else None,
        packages=container.packages,
        mounts=[settings.root / mount for mount in container.mounts],
        screen=screen,
        # Tools such as Vite write into the folder of the game that they serve.
        writable=container.writable or serves or bool(game.url and game.command),
        limits=limits,
        say=notice,
    )


def _open(command: Sequence[str], settings: Settings, env: Mapping[str, str], **options: Any) -> Box:
    try:
        return open_box(command, folder=settings.folder, env=env, **options)
    except ProgramNotStartedError as error:
        raise GameNotStarted(error.message, error.fix) from error


def program(settings: Settings) -> tuple[Sequence[str], dict[str, str]]:
    """The command that speaks the protocol, and its own environment variables."""
    game = settings.game
    if game.how == "screen":
        return _screen_command(settings), dict(game.env)
    engine = next((one for one in engines.engines() if one.name == game.engine), None)
    if game.command:
        environment = engine.function("environment") if engine else None
        return command_words(game.command), {**game.env, **(environment(settings) if environment else {})}
    if engine is not None:
        start = engine.function("start")
        if start is not None:
            command, env = start(settings)
            return command, {**env, **game.env}
    raise GameNotStarted(
        "playtester.toml does not say how to start the game.",
        'Add command = "..." under [game], with the program.',
    )


def _of_engine(settings: Settings, name: str) -> Any:
    """What the engine's adapter says about its own start, or None."""
    game = settings.game
    known = {engine.name for engine in engines.engines()}
    if game.how != "adapter" or game.command or game.engine not in known:
        return None
    return engines.engine(game.engine).function(name)


def _contained(settings: Settings) -> Settings:
    """An engine may need more in a container, such as the engine itself."""
    contain = _of_engine(settings, "contain") if settings.container.use != "none" else None
    return settings if contain is None else contain(settings)


def _screen_command(settings: Settings) -> list[str]:
    game, screen = settings.game, settings.screen
    flags = {
        "--command-json": json.dumps(command_words(game.command)) if game.command else "",
        "--url": game.url,
        "--name": game.name,
        "--about": game.about,
        "--size": screen.size,
        "--time": screen.time,
        "--speed": screen.speed,
        "--settle": screen.settle,
        "--picture": screen.picture,
    }
    given = [word for flag, value in flags.items() if value != "" for word in (flag, str(value))]
    return [sys.executable, "-m", "playtester.screen", *given]


def _start_program(settings: Settings, notice: Notice, beside: Box | None = None) -> Start:
    settings = _contained(settings)
    game = settings.game
    command, env = program(settings)

    def start(seed: int | None = None) -> Running:
        with Listener(game.start_seconds) as listener:
            whole = {**env, **listener.environment}
            if seed is not None:
                whole["PLAYTESTER_SEED"] = str(seed)
            box = _open_game_box(command, settings, whole, listener.address, notice, beside)
            try:
                notice("Waiting for the game to start.")
                connection = listener.wait(game.start_seconds, lambda: box.exit_code is not None)
                if connection is None:
                    raise _never_came(settings, listener, box)
            except BaseException:
                box.close()
                raise
        return Running(connection, box)

    return start


def _never_came(settings: Settings, listener: Listener, box: Box) -> GameNotStarted:
    code = box.exit_code
    log = box.log()
    screen = settings.game.how == "screen"
    if listener.turned_away:
        return GameNotStarted(
            f"The game connected, but {listener.turned_away[-1]}.",
            "Correct the adapter. PROTOCOL.md says how a game says hello.",
            log=log,
            exit_code=code,
        )
    if code is not None:
        return GameNotStarted(
            f"The game ended with exit code {code} before it connected.",
            box.hint
            or "Its last lines say why."
            + ("" if screen else " If it ran well, the adapter is not switched on: see its README.md."),
            log=log,
            exit_code=code,
        )
    if listener.has_silent:
        return GameNotStarted(
            f"The game connected, but did not say hello within {settings.game.start_seconds:g} seconds.",
            "If it only needs long to load, raise start_seconds under [game]. Its log may say more.",
            log=log,
        )
    return GameNotStarted(
        f"The game runs, but its adapter did not connect within {settings.game.start_seconds:g} seconds.",
        "Is the adapter in the game and switched on? For a game that starts slowly, raise start_seconds.",
        log=log,
    )


def _write_secret(file: Path, text: str) -> None:
    """Only this person may read it, and whoever watches the file never sees half of it."""
    part = file.with_name(f".{file.name}.part")
    part.unlink(missing_ok=True)
    with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
        out.write(text)
    part.replace(file)


def _start_by_hand(settings: Settings, notice: Notice) -> Start:
    def start(seed: int | None = None) -> Running:
        files = [own_folder(settings.root) / "connect.json"]
        words = "Now start your game and connect it to playtester. The adapter's README.md says how."
        if settings.game.engine in {engine.name for engine in engines.engines()}:
            ask = engines.engine(settings.game.engine).function("by_hand")
            if ask is not None:
                more, words = ask(settings)
                files += more
        with Listener() as listener:
            where = {"address": listener.address, "token": listener.token}
            try:
                for file in files:
                    _write_secret(file, json.dumps(where))
                for key, value in where.items():
                    words = words.replace(f"{{{key}}}", value)
                notice(words)
                if notice is silent:
                    # whoever waits for a person must say so, also where nobody asked for news
                    print(words, file=sys.stderr, flush=True)
                connection = listener.wait(LISTEN_SECONDS)
            finally:
                for file in files:
                    file.unlink(missing_ok=True)
            if connection is None:
                why = f" A program connected, but {listener.turned_away[-1]}." if listener.turned_away else ""
                raise GameNotStarted(f"No game connected within {LISTEN_SECONDS // 60} minutes.{why}")
        return Running(connection)

    return start


def own_folder(root: Path) -> Path:
    """`.playtester` in the game's repository. It keeps itself out of git."""
    folder = root / OWN_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(FileExistsError), (folder / ".gitignore").open("x", encoding="utf-8") as out:
        out.write("*\n")
    return folder
