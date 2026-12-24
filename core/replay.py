"""Watch a recorded game: a page in the browser, one HTML file to share, or a GIF."""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import mimetypes
import os
import re
import tomllib
import webbrowser
from collections.abc import Iterator, Sequence
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core import clicks, tasks
from core.errors import UsageError
from core.films import Player, player_for, players, watch, watcher
from core.probes import load_environment
from core.rollouts import (
    BAD_DATA,
    PostedRollout,
    environment_directory,
    load_catalog,
    load_record,
    load_replay,
)
from core.tasks import Task, find_task
from interfaces import Replay, RolloutRecord
from interfaces.serialization import JsonObject

TEMPLATE = Path(__file__).resolve().parent / "replay_viewer" / "viewer.html"
OWN_RUNS = tasks.REPO / "runs"
FIRST_WATCH = "multi_agent_4p"
GIF_WIDTH = 384
CAPTION_SIZE = 14
STEP_MS = 350
CLIP_MS = 120
LAST_STEP_MS = 2000


def find_watcher(path: Path) -> Path | None:
    """The page that a task brings for its own attempts, for the folder of one."""
    if not (path / "rollout.json").is_file():
        return None
    return watcher(find_task(load_record(path).task))


def _own_runs(task: Task, model: str | None) -> list[Path]:
    """The attempts made on this machine that can be watched, the newest last."""
    found = []
    for file in sorted(OWN_RUNS.glob("*/rollout/rollout.json")):
        record = load_record(file.parent)
        if record.task == task.id and (model or "") in record.model and (record.has_replay or watcher(task)):
            found.append(file.parent)
    return found


def find_rollout(name: str, model: str | None = None) -> Path:
    """A rollout folder or replay.json as given, or the best game posted for a task: a win if there is one.

    Without a posted one it is your own newest, from `runs/`.
    """
    path = Path(name)
    if path.exists():
        file = path / "replay.json" if path.is_dir() else path
        if not file.is_file() and find_watcher(path) is None:
            raise UsageError(
                f"{name} has no replay.json: no game was played in it, so there is nothing to watch"
            )
        return path
    if path.suffix or ("/" in name and name.count("/") != 2):
        raise UsageError(f"there is no folder or file at {name}")
    try:
        task = find_task(name)
    except UsageError as error:
        raise UsageError(f"{error} `replay` also takes a rollout folder, a replay.json or a game") from None
    posted = load_catalog().select(task=task.id, model=model).rollouts

    def merit(rollout: PostedRollout) -> tuple[bool, bool, str]:
        return rollout.current, rollout.record.verdict.passed, rollout.record.started_at

    watchable = sorted((r for r in posted if r.record.has_replay or watcher(task)), key=merit)
    if not watchable:
        if own := _own_runs(task, model):
            return own[-1]
        who = f" by a model called {model!r}" if model else ""
        raise UsageError(f"no game has been posted for {task.path.name}{who}, so there is nothing to watch")
    return watchable[-1].path


def saved_frames(path: Path) -> list[Path]:
    """Pictures the grader saved, for games the shipped environment cannot draw.

    `0003.png` shows state 3. `0003_00.png`, `0003_01.png`... are optional and play on the way to it.
    """
    folder = (path if path.is_dir() else path.parent) / "frames"
    return sorted(p for p in folder.glob("*.png") if "_" not in p.stem)


def clip_frames(state: Path) -> list[Path]:
    return sorted(state.parent.glob(f"{state.stem}_*.png"))


def open_replay(path: Path) -> tuple[Replay, RolloutRecord | None]:
    """Accepts a rollout folder or a replay.json, and picks up the rollout.json beside it."""
    file = path / "replay.json" if path.is_dir() else path
    has_record = (file.parent / "rollout.json").is_file()
    replay = clicks.with_every_click(load_replay(file), file.parent / "transcript.jsonl")
    return replay, load_record(file.parent) if has_record else None


def render_states(replay: Replay, frames: Sequence[Path] = ()) -> Iterator[bytes]:
    """A PNG of every state: the saved frames if there are any, or else drawn by the environment."""
    if frames:
        if len(frames) != len(replay.steps) + 1:
            raise ValueError(f"expected {len(replay.steps) + 1} saved frames, found {len(frames)}")
        yield from (f.read_bytes() for f in frames)
        return
    environment = load_environment(environment_directory(replay.environment))
    for state in (replay.initial_state, *(s.state for s in replay.steps)):
        environment.load_state(state)
        yield environment.render_png()


def _ringed(replay: Replay, step: int, png: bytes) -> bytes:
    """The picture with a ring where the agent clicked in this step. The page draws its own rings."""
    action = replay.steps[step - 1].action if step else None
    tiles = replay.initial_state.get("grid")
    if action is None or "click" not in action.args or not tiles:
        return png
    return clicks.ring(png, action.args["click"], action.name, len(tiles[0]))


def shown_states(replay: Replay, frames: Sequence[Path] = ()) -> Iterator[bytes]:
    """A PNG of every state, with a ring where the agent clicked."""
    for step, png in enumerate(render_states(replay, frames)):
        yield _ringed(replay, step, png)


def seat_labels(replay: Replay, record: RolloutRecord | None) -> list[str]:
    """Which model plays which side. Sides are named by the grader in `meta.sides`, player 1 first."""
    sides = [str(s) for s in replay.meta.get("sides", ())]
    models = [p.model for p in record.players] if record else []
    if len(models) < 2 and len(sides) < 2:
        return []
    count = max(len(sides), len(models))
    names = [sides[i] if i < len(sides) else f"Player {i + 1}" for i in range(count)]
    return [f"{n}: {models[i]}" if i < len(models) else n for i, n in enumerate(names)]


def _data_uri(data: bytes, mime_type: str) -> str:
    return f"data:{mime_type};base64,{base64.b64encode(data).decode()}"


def _artwork(replay: Replay, saved: Sequence[Path]) -> JsonObject:
    """The environment's own `web/render.js` and sprites, or drawn frames when it has no usable module."""
    directory = environment_directory(replay.environment)
    module = directory / "web" / "render.js"
    states = (replay.initial_state, *(s.state for s in replay.steps))
    if not saved and module.is_file() and all(s.get("grid") for s in states):
        source = module.read_text(encoding="utf-8")
        # A module that imports others cannot run from a single file.
        if not re.search(r"^\s*(?:import\b|export\b.*\bfrom\b)", source, re.MULTILINE):
            return {"module": source, "assets": _inline_images(directory / "assets")}
    frames: dict[str, int] = {}

    def number(png: bytes) -> int:
        return frames.setdefault(_data_uri(png, "image/png"), len(frames))

    order = [number(png) for png in render_states(replay, saved)]
    clips = [[number(f.read_bytes()) for f in clip_frames(state)] for state in saved]
    return {"frames": list(frames), "order": order, "clips": clips, "clip_ms": CLIP_MS}


def _inline_images(assets: Path) -> dict[str, str]:
    images: dict[str, str] = {}
    for file in sorted(p for p in assets.rglob("*") if p.is_file()):
        mime_type = mimetypes.guess_type(file.name)[0] or ""
        if mime_type.startswith("image/"):
            images[file.relative_to(assets).as_posix()] = _data_uri(file.read_bytes(), mime_type)
    return images


def display_names(replay: Replay, record: RolloutRecord | None) -> dict[str, str | None]:
    """What people call the game and the task, and who made the art. A shared replay has to carry that credit.

    Falls back to the ids for anything not in this repository.
    """
    settings = environment_directory(replay.environment) / "environment.toml"
    game, art = replay.environment, None
    if settings.is_file():
        about = tomllib.loads(settings.read_text(encoding="utf-8"))
        game = str(about["title"])
        if "author" in about and "art_license" in about:
            license_name = re.sub(r"^CC-(.+)-([\d.]+)$", r"CC \1 \2", str(about["art_license"]))
            art = f"Art by {about['author']}, {license_name}"
    if record is None:
        return {"game": game, "task": None, "art": art}
    # Only this task is read, so that a half-written one elsewhere cannot stop a replay.
    environment, _, name = record.task.rpartition("/")
    try:
        task = tasks.load_task(environment_directory(environment).parent / "derived_tasks" / name)
    except BAD_DATA:
        return {"game": game, "task": record.task, "art": art}
    return {"game": game, "task": task.title, "art": art}


def build_html(replay: Replay, record: RolloutRecord | None = None, frames: Sequence[Path] = ()) -> str:
    """One page with everything inside, so it works from a web server or straight from disk."""
    data = {
        "replay": replay.to_json(),
        "record": None if record is None else record.to_json(),
        "seats": seat_labels(replay, record),
        "names": display_names(replay, record),
        "artwork": _artwork(replay, frames),
    }
    # Without "<", nothing in the data can close the script tag it sits in.
    text = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", text, 1)


def _resize(png: bytes, width: int) -> Image.Image:
    """Shrinks large pictures smoothly. Small ones grow by a whole number, so their pixels stay crisp."""
    with Image.open(io.BytesIO(png)) as image:
        picture = image.convert("RGB")
    if picture.width < width:
        scale = math.ceil(width / picture.width)
        return picture.resize((picture.width * scale, picture.height * scale), Image.Resampling.NEAREST)
    height = round(picture.height * width / picture.width)
    return picture.resize((width, height), Image.Resampling.LANCZOS)


def _captioned(picture: Image.Image, seats: Sequence[str]) -> Image.Image:
    """The picture with a strip below it that says who plays which side."""
    if not seats:
        return picture
    font = ImageFont.load_default(CAPTION_SIZE)
    line = CAPTION_SIZE + 6
    out = Image.new("RGB", (picture.width, picture.height + line * len(seats) + 6), (24, 24, 24))
    out.paste(picture, (0, 0))
    draw = ImageDraw.Draw(out)
    for number, text in enumerate(seats):
        draw.text((8, picture.height + 4 + line * number), text, font=font, fill=(240, 240, 240))
    return out


def build_gif(
    replay: Replay, saved: Sequence[Path] = (), seats: Sequence[str] = (), width: int = GIF_WIDTH
) -> bytes:
    frames: list[Image.Image] = []
    durations: list[int] = []

    def add(png: bytes, duration: int) -> None:
        picture = _captioned(_resize(png, width), seats)
        frames.append(picture.quantize(colors=128, dither=Image.Dither.NONE))
        durations.append(duration)

    before = b""
    for index, png in enumerate(render_states(replay, saved)):
        if index and clicks.did_something(replay.steps[index - 1]):
            # First the board as it was, or the ring would seem to be around what moved there.
            add(_ringed(replay, index, before), STEP_MS)
        before = png
        for clip in clip_frames(saved[index]) if saved else ():
            add(clip.read_bytes(), CLIP_MS)
        add(_ringed(replay, index, png), STEP_MS)
    durations[-1] = LAST_STEP_MS
    out = io.BytesIO()
    frames[0].save(
        out, "GIF", save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True
    )
    return out.getvalue()


def make_server(html: str, port: int = 0) -> HTTPServer:
    """Serves the one page on this machine only."""
    body = html.encode()

    class Page(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            found = self.path == "/"
            self.send_response(200 if found else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body) if found else 0))
            self.end_headers()
            if found:
                self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            """Requests for one local page are not worth printing."""

    class Server(HTTPServer):
        allow_reuse_address = os.name != "nt"  # on Windows it would let two programs share a port

    return Server(("127.0.0.1", port), Page)


def find_film(name: str) -> tuple[Player, Path] | None:
    """A film file, or the name of a game that has a film to show. None means that it is a replay."""
    if Path(name).is_file():
        player = player_for(Path(name))
        return (player, Path(name)) if player else None
    named = players().get(name)
    return (named, named.first) if named else None


def show_film(args: argparse.Namespace, player: Player, film: Path) -> bool:
    if args.gif or args.model:
        raise UsageError(f"{player.game} is shown in its own player, which works without --gif and --model")
    if film == player.first:
        print(f"{player.game}: {player.note}")
    return show_page(args, player.page(film))


def attempt_note(record: RolloutRecord) -> str:
    players = " and ".join(p.model for p in record.players) or record.model
    return f"{players}: {record.verdict.summary}"


def show_attempt(args: argparse.Namespace, script: Path, folder: Path) -> bool:
    record = load_record(folder)
    if args.gif:
        raise UsageError(f"{record.task} is shown in its own page, which works without --gif")
    print(f"{record.task} by {attempt_note(record)}")
    return show_page(args, watch(script, folder, attempt_note(record)))


def replay_page(path: Path) -> str:
    """The page of one recorded attempt, in the task's or the game's own player if there is one."""
    if script := find_watcher(path):
        return watch(script, path, attempt_note(load_record(path)))
    replay, record = open_replay(path)
    player = players().get(replay.environment.rpartition("/")[2])
    if player and player.from_replay:
        who = f"{record.model}: {record.verdict.summary}" if record else ""
        return player.replay_page(replay, who)
    return build_html(replay, record, saved_frames(path))


def show_learning(args: argparse.Namespace) -> bool:
    if args.gif or args.model:
        raise UsageError("--learn opens a page of its own, without --gif and --model")
    player = players().get(args.path)
    if player is None or player.learn is None:
        games = ", ".join(name for name, p in players().items() if p.learn)
        raise UsageError(
            f"--learn needs the name of a game with a bot that was trained: {games or 'none yet'}"
        )
    return show_page(args, player.learn_page())


def show_pair(args: argparse.Namespace) -> bool:
    if args.gif or args.model or args.learn:
        raise UsageError("--pair opens a page of its own, without --gif, --model and --learn")
    player = players().get(args.path)
    if player is None or player.pair is None:
        games = ", ".join(name for name, p in players().items() if p.pair)
        raise UsageError(f"--pair needs the name of a game with two recorded bots: {games or 'none yet'}")
    return show_page(args, player.pair_page())


def show_page(args: argparse.Namespace, page: str) -> bool:
    if args.html:
        args.html.write_text(page, encoding="utf-8")
        print(f"wrote {args.html}")
        return True
    return serve_page(args, page)


def cmd_replay(args: argparse.Namespace) -> bool:
    if args.pair:
        return show_pair(args)
    if args.learn:
        return show_learning(args)
    if found := find_film(args.path):
        return show_film(args, *found)
    path = find_rollout(args.path, args.model)
    if script := find_watcher(path):
        return show_attempt(args, script, path)
    replay, record = open_replay(path)
    frames = saved_frames(path)
    if record:
        print(f"{record.task} by {record.model}: {record.verdict.summary}")
    if args.gif:
        args.gif.write_bytes(build_gif(replay, frames, seat_labels(replay, record)))
        print(f"wrote {args.gif}")
        if not args.html:
            return True
        # Both were asked for, so the page is the plain viewer, which shows the same pictures.
        args.html.write_text(build_html(replay, record, frames), encoding="utf-8")
        print(f"wrote {args.html}")
        return True
    return show_page(args, replay_page(path))


def serve_page(args: argparse.Namespace, html: str) -> bool:
    try:
        page = make_server(html, args.port)
    except OSError as error:
        raise UsageError(f"cannot use port {args.port}: {error.strerror}. Try another with --port") from error
    with page as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"{url}  (Ctrl+C to stop)", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
    return True


def output_file(text: str) -> Path:
    """For argparse: a file to write, in a folder that is there."""
    path = Path(text)
    if not path.parent.is_dir():
        raise argparse.ArgumentTypeError(f"there is no folder {path.parent}")
    return path


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    replay = commands.add_parser("replay", help="watch a recorded game, or export it")
    replay.add_argument(
        "path", nargs="?", default=FIRST_WATCH,
        help=f"a task, a rollout folder, a replay.json, or a game with films. Default: {FIRST_WATCH}",
    )  # fmt: skip
    replay.add_argument("--model", help="with a task name: any part of the model to watch")
    replay.add_argument("--html", type=output_file, metavar="FILE", help="write one self-contained page")
    replay.add_argument("--gif", type=output_file, metavar="FILE", help="write an animated GIF")
    replay.add_argument("--learn", action="store_true", help="with a game: watch its bot learn, run by run")
    replay.add_argument("--pair", action="store_true", help="with a game: watch two bots that play together")
    replay.add_argument("--no-open", action="store_true", help="serve the page without opening a browser")
    replay.add_argument("--port", type=int, default=0, help="default: any free port")
    replay.set_defaults(run=cmd_replay)
