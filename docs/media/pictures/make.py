"""Draw a small picture for tasks that have no picture from an attempt, and a poster for each game.

uv run python docs/media/pictures/make.py [name ...]    # needs Node with Playwright

They go to `<task>/picture.jpg` and `<game>/poster.jpg`, where `core.cli gallery` finds them.

Everything shown is real: the task's own data, its reference solution, or a run of the bot that it is about.
Only the village of `twelve_wells` is a scene built from the rules of the task.
"""

from __future__ import annotations

import importlib
import itertools
import json
import random
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[2]
GAMES = REPOSITORY / "playtest_environments" / "pl" / "playglutamate"
ROOT, WOOD = GAMES / "deeproot", GAMES / "wickerwood"
SIZE = (480, 300)

type Json = dict[str, Any]


def module(folder: Path, name: str) -> Any:
    sys.path.insert(0, str(folder))
    # Two tasks have a module called `bot`. The one from this folder is meant.
    known = getattr(sys.modules.get(name), "__file__", None)
    if known and "." not in name and not Path(known).is_relative_to(folder):
        del sys.modules[name]
    return importlib.import_module(name)


def calls(task: Path) -> list[Json]:
    solution: list[Json] = json.loads((task / "task" / "solution" / "actions.json").read_text("utf-8"))
    return solution


def save(picture: Image.Image, name: str) -> None:
    [task] = GAMES.glob(f"*/derived_tasks/{name}")
    small = picture.convert("RGB").resize(SIZE, Image.Resampling.LANCZOS)
    small.save(task / "picture.jpg", quality=80)


def grid(files: list[Path], across: int) -> Image.Image:
    pictures = [Image.open(file).convert("RGB") for file in files]
    down, gap = -(-len(files) // across), 8
    width, height = (960 - gap * (across - 1)) // across, (600 - gap * (down - 1)) // down
    sheet = Image.new("RGB", (960, 600), (18, 16, 30))
    for n, picture in enumerate(pictures):
        # Cut to the shape of the place, from the middle.
        scale = max(width / picture.width, height / picture.height)
        size = (round(picture.width * scale), round(picture.height * scale))
        left, top = (size[0] - width) // 2, (size[1] - height) // 2
        part = picture.resize(size, Image.Resampling.LANCZOS).crop((left, top, left + width, top + height))
        sheet.paste(part, (n % across * (width + gap), n // across * (height + gap)))
    return sheet


def shoot(
    page: str, out: Path, query: str = "", script: str = "", size: tuple[int, int] = (800, 500)
) -> Path:
    html = out.with_suffix(".html")
    html.write_text(page, encoding="utf-8")
    command = ["node", HERE / "shoot.js", html, out, query, script, str(size[0]), str(size[1])]
    subprocess.run(command, check=True)
    return out


def film_page(film: Json) -> str:
    page: str = module(ROOT / "environment" / "web", "film_page").build_page(json.dumps(film).encode(), "")
    return page


def moment(film: Json, frame: int, folder: Path) -> Path:
    """One step of a run, seen from close by, as in the task `what_went_wrong`."""
    (folder / "page.html").write_text(film_page(film), encoding="utf-8")
    plan = {"width": 640, "height": 400, "frames": {"picture": frame}}
    (folder / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    script = ROOT / "derived_tasks" / "what_went_wrong" / "render" / "photograph.js"
    subprocess.run(["node", script, folder / "page.html", folder / "plan.json", folder], check=True)
    return folder / "picture.png"


CUT = """(frame) => {
  const player = window.deeproot, { film } = player;
  player.seek(player.timeline.second(frame) + 0.02, 0.4);
  const keeper = film.playerAt(frame).pos, ground = 29;
  const target = [keeper[0], (keeper[1] + ground) / 2 + 1, keeper[2]];
  const far = Math.max(15, (ground - keeper[1]) * 1.5 + 8), side = keeper[2] > film.size[2] / 2 ? 1 : -1;
  const eye = add3(target, [far * 0.3, far * 0.25, far * side]);
  const slice = { axis: 2, side, at: Math.floor(keeper[2]) };
  // Creatures on the part that is cut away would hang in the air.
  const all = film.mobsAt.bind(film);
  film.mobsAt = (time) => all(time).filter((mob) => side * (mob.pos[2] - keeper[2]) < 1);
  player.manual = {};
  player.manualView = () => ({ eye, target, fov: 0.85, shot: "cut", free: true, slice });
  player.draw(1);
}"""


def first_night(folder: Path) -> Image.Image:
    """The reference solution, shut in while a husk waits outside."""
    task = ROOT / "derived_tasks" / "first_night"
    session = module(task / "task" / "session", "night_session").NightSession()
    from interfaces import ToolCall

    for entry in calls(task):
        session.call(ToolCall.from_json(entry))
    _, recorder = module(ROOT / "environment", "deeproot.__main__").play(
        module(task / "task" / "shared", "night_rules").SEED,
        [{"name": name, "args": args} for name, args in session.export()["steps"]],
    )
    film = recorder.film()
    # The step at which most husks are about, and the island cut open where the player sits.
    night = range(420, 740)
    frame = max(night, key=lambda n: sum(mob["kind"] == "husk" for mob in film["frames"][n]["mobs"]))
    script = f"({CUT})({frame})"
    return Image.open(shoot(film_page(film), folder / "night.png", "still&sharp&motion&bare&every", script))


def build_the_bot(folder: Path) -> Image.Image:
    """Six worlds that a bot could meet. These are seeds 1 to 6, not the hidden ones."""
    game = module(ROOT / "environment", "deeproot.engine").Game
    recorder = module(ROOT / "environment", "deeproot.film").Recorder
    files = [
        shoot(film_page(recorder(game(s)).film()), folder / f"{s}.png", "still&sharp&motion&bare&at=1.6")
        for s in range(1, 7)
    ]
    return grid(files, 3)


def fix_the_bot(folder: Path) -> Image.Image:
    """The damaged bot of the task, a few steps before it is lost in the world of seed 1."""
    bot = module(ROOT / "derived_tasks" / "fix_the_bot" / "task" / "workspace" / "bot", "bot").Bot()
    game = module(ROOT / "environment", "deeproot.engine").Game(1)
    recorder = module(ROOT / "environment", "deeproot.film").Recorder(game)
    while game.status == "playing":
        action = bot.act(json.loads(json.dumps(game.observe())))
        game.step(action["name"], action.get("args"))
        recorder.frame()
    return Image.open(moment(recorder.film(), game.step_count - 6, folder))


def night_bot(folder: Path) -> Image.Image:
    """The example bot of the task at the first blow of a husk, in the world of seed 3."""
    bot = module(ROOT / "derived_tasks" / "night_bot" / "task" / "workspace" / "bot", "bot").Bot()
    game = module(ROOT / "environment", "deeproot.engine").Game(3)
    recorder = module(ROOT / "environment", "deeproot.film").Recorder(game)
    while game.players[0].health == 20:
        action = bot.act(json.loads(json.dumps(game.observe())))
        game.step(action["name"], action.get("args"))
        recorder.frame()
    return Image.open(moment(recorder.film(), game.step_count, folder))


def where_was_this(folder: Path) -> Image.Image:
    """Two of the task's photos, and a part of its map."""
    files = ROOT / "derived_tasks" / "where_was_this" / "task" / "workspace"
    with Image.open(files / "map.png") as whole:
        whole.convert("RGB").crop((28, 28, 28 + 640, 28 + 400)).save(folder / "map.png")
    return grid([files / "photos" / "photo_08.jpg", folder / "map.png", files / "photos" / "photo_03.jpg",
                 files / "photos" / "photo_09.jpg"], 2)  # fmt: skip


def what_went_wrong(folder: Path) -> Image.Image:
    """Four of the task's pictures, shuffled as the agent gets them."""
    files = ROOT / "derived_tasks" / "what_went_wrong" / "task" / "workspace" / "pictures"
    return grid([files / "run_6" / f"{letter}.jpg" for letter in "BCEF"], 2)


def draw_the_world(folder: Path) -> Image.Image:
    """Four of the example pictures that the agent gets."""
    files = ROOT / "derived_tasks" / "draw_the_world" / "task" / "workspace" / "examples"
    return grid([files / "world_a" / "picture_1.png", files / "world_b" / "picture_2.png",
                 files / "world_a" / "picture_4.png", files / "world_b" / "picture_3.png"], 2)  # fmt: skip


def down_to_the_roots(folder: Path) -> Image.Image:
    """The reference solution in the fight: the worm lies stunned, and the keeper strikes."""
    task = ROOT / "derived_tasks" / "down_to_the_roots"
    rules = module(task / "task" / "shared", "roots_rules")
    session = module(task / "task" / "session", "roots_session").RootsSession()
    from interfaces import ToolCall

    for entry in calls(task):
        session.call(ToolCall.from_json(entry))
    steps = [*rules.FIRST_DAY, *session.export()["steps"]]
    _, recorder = module(ROOT / "environment", "deeproot.__main__").play(
        rules.SEED, [{"name": name, "args": args} for name, args in steps]
    )
    film = recorder.film()
    blows = [
        n
        for n, frame in enumerate(film["frames"])
        if frame["player"]["act"] == "attack"
        and any(mob["kind"] == "gnaw" and mob["act"] == "stunned" for mob in frame["mobs"])
    ]
    return Image.open(moment(film, blows[len(blows) // 2], folder))


def two_bots_one_world(folder: Path) -> Image.Image:
    """The shared fight on seed 4242, won by our pair that talks: one holds the root, the other strikes."""
    film = module(ROOT / "environment" / "web", "recorded_runs").play_again("pair_agreeing", folder)
    # One picture for both, not a half for each.
    script = """(() => {
      const { timeline } = deeproot;
      timeline.together = () => true;
      deeproot.seek(timeline.second(1422));
      deeproot.draw(1);
    })()"""
    page = film_page(json.loads(film))
    return Image.open(shoot(page, folder / "fight.png", "still&sharp&motion&bare", script))


VILLAGE = """(others) => {
  const player = deeproot, { film, actors } = player;
  const looks = [
    { ...OUTFITS[0], hood: [0.95, 0.72, 0.25], belt: [0.5, 0.32, 0.12] },
    { ...OUTFITS[1], hood: [0.52, 0.42, 0.8], belt: [0.28, 0.2, 0.45] },
  ];
  const draw = actors.creature.bind(actors);
  actors.creature = (mob, time) => {
    if (mob.kind !== "keeper") return draw(mob, time);
    actors.keeper({ ...mob, walked: 0, pitch: 0 }, time, 0.2, mob.look ? looks[mob.look - 1] : OUTFITS[1]);
  };
  film.mobsAt = () => others;
  player.manual = {};
  const eye = [25, 26, 48];
  player.manualView = () => ({ eye, target: [28.5, 6, 29.5], fov: 0.75, shot: "village", free: true });
  player.seek(4);
  player.draw(1);
}"""


def twelve_wells(folder: Path) -> Image.Image:
    """A scene built for this picture: fields and springs of village 1, at half size, with seven wells dug.

    The village of the task is another one, and nothing here shows where its springs are.
    """
    task = ROOT / "derived_tasks" / "twelve_wells" / "task"
    village = module(task / "shared", "twelve_wells_rules").Village(seed=1)
    size, level = (62, 16, 56), 6
    palette = ["air", "stone", "dirt", "grass", "sand", "water", "log", "leaves", "plank", "sapling",
               "flower_red", "flower_blue", "tall_grass"]  # fmt: skip
    world: dict[tuple[int, int, int], str] = {}
    luck = random.Random(1)
    for x in range(size[0]):
        for z in range(size[2]):
            edge = max(abs(x - 30.5) / 29, abs(z - 27) / 25) + luck.random() * 0.04
            if edge > 1:
                continue
            for y in range(level):
                world[x, y, z] = "stone" if y < 3 else "dirt"
            world[x, level, z] = "grass"
            if luck.random() < 0.12:
                world[x, level + 1, z] = luck.choice(palette[-3:])
    keepers = []
    for place, (soil, (column, row)) in enumerate(zip(village.soil, village.springs, strict=True)):
        left, top = 9 + place % 4 * 11, 11 + place // 4 * 11
        for x in range(left, left + 10):
            for z in range(top, top + 10):
                world[x, level, z] = "sand" if soil == "sand" else "dirt"
                world.pop((x, level + 1, z), None)
        x = left + min(8, max(1, (column - 1) // 2))
        z = top + min(8, max(1, (row - 1) // 2))
        if place not in (1, 4, 7, 9, 10):
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    world[x + dx, level + 1, z + dz] = "stone" if dx or dz else "water"
        if place in (1, 4, 7, 9):
            keepers.append([left + 5.5, level + 1, top + 5.5])
    for x, z in ((5, 7), (56, 9), (4, 30), (57, 34), (30, 5)):
        for y in range(level + 1, level + 5):
            world[x, y, z] = "log"
        for dx, dy, dz in itertools.product((-2, -1, 0, 1, 2), (3, 4, 5), (-2, -1, 0, 1, 2)):
            if abs(dx) + abs(dz) + (dy == 5) < 4:
                world.setdefault((x + dx, level + dy, z + dz), "leaves")
    ids = [
        palette.index(world.get((x, y, z), "air"))
        for y in range(size[1])
        for z in range(size[2])
        for x in range(size[0])
    ]
    player = {"pos": keepers[0], "yaw": 180, "pitch": 0, "health": 20, "food": 20, "held": "", "act": "idle"}
    film = {"schema": "deeproot-film/1", "seed": 1, "synthetic": True, "size": size, "palette": palette,
            "blocks": [[key, len(list(run))] for key, run in itertools.groupby(ids)],
            "frames": [{"step": 0, "day": 0.4, "player": player, "mobs": [], "set": []}],
            "result": {}}  # fmt: skip
    others = [
        {"id": n, "kind": "keeper", "pos": at, "yaw": yaw, "act": "idle", "look": n}
        for n, (at, yaw) in enumerate(zip(keepers[1:], (40, -30, 20), strict=True))
    ]
    script = f"({VILLAGE})({json.dumps(others)})"
    return Image.open(shoot(film_page(film), folder / "wells.png", "still&sharp&motion&bare", script))


def strange_worms(folder: Path) -> Image.Image:
    """Four fights against four worms, with the same sensible tactics. None of them is a hidden worm."""
    strange = module(ROOT / "derived_tasks" / "strange_worms" / "task" / "shared", "strange")
    recorder = module(ROOT / "environment", "deeproot.film").Recorder
    films: list[Json] = []

    class Watched(strange.StrangeGame):  # type: ignore[misc, name-defined]
        def ready(self, worm: Any, luck: random.Random) -> None:
            super().ready(worm, luck)
            self.seen = recorder(self)

        def step(self, *action: Any) -> Any:
            done = super().step(*action)
            self.seen.frame()
            films[-1:] = [self.seen.film()]
            return done

    game, strange.StrangeGame = strange.StrangeGame, Watched
    files = []
    try:
        for n, seed in enumerate((1, 2, 3, 4)):
            films.append({})
            strange.fight(strange.Worm.random(random.Random(seed)), strange.Tactics(2, 4, 1, 0, 0, 1), n + 5)
            frames = films[-1]["frames"]
            near = [k for k, frame in enumerate(frames) if frame["player"]["act"] == "attack"]
            place = folder / str(n)
            place.mkdir()
            files.append(moment(films[-1], near[len(near) // 2] if near else len(frames) // 2, place))
    finally:
        strange.StrangeGame = game
    return grid(files, 2)


def predict_the_board(folder: Path) -> Image.Image:
    """Four of the ten boards as they are at the start, drawn with the pictures of the game."""
    task = GAMES / "carrot_count_sheep_level_1" / "derived_tasks" / "predict_the_board" / "task"
    draw = module(GAMES / "carrot_count_sheep_level_1" / "environment", "carrot_count_sheep.render").draw
    questions = json.loads((task / "shared" / "questions.json").read_text("utf-8"))
    sheet = Image.new("RGB", (960, 600), (18, 16, 30))
    for n, question in enumerate(questions[-4:]):
        rows = question["board"]
        cells = [(x, y, letter) for y, row in enumerate(rows) for x, letter in enumerate(row)]
        state = {
            "grid": ["".join("." if c in "@123456789" else c for c in row) for row in rows],
            "players": [[x, y] for x, y, c in cells if c == "@"],
            "sheep": [[x, y, int(c)] for x, y, c in cells if c.isdigit()],
        }
        board = draw(state).convert("RGB")
        scale = min(470 / board.width, 290 / board.height)
        size = (round(board.width * scale), round(board.height * scale))
        left, top = n % 2 * 485 + (475 - size[0]) // 2, n // 2 * 305 + (295 - size[1]) // 2
        sheet.paste(board.resize(size, Image.Resampling.LANCZOS), (left, top))
    return sheet


def rom_task(name: str) -> Path:
    return GAMES / "dendrology_battle" / "derived_tasks" / name / "task" / "verifier"


def extract_first_frame(folder: Path) -> Image.Image:
    """The first picture of the ROM, which the task asks for."""
    screen = Image.open(rom_task("extract_first_frame") / "first_frame.png").convert("RGB")
    return screen.resize((960, 640), Image.Resampling.NEAREST).crop((0, 20, 960, 620))


def extract_sprites(folder: Path) -> Image.Image:
    """The four sprites that the task asks for."""
    sheet = Image.new("RGB", (960, 600), (44, 74, 66))
    for n, file in enumerate(sorted((rom_task("extract_sprites") / "sprites").glob("*.png"))):
        sprite = Image.open(file).convert("RGBA")
        scale = 280 // max(sprite.size)
        sprite = sprite.resize((sprite.width * scale, sprite.height * scale), Image.Resampling.NEAREST)
        left, top = 240 + n % 2 * 480 - sprite.width // 2, 150 + n // 2 * 300 - sprite.height // 2
        sheet.paste(sprite, (left, top), sprite)
    return sheet


def extract_audio(folder: Path) -> Image.Image:
    """The second of sound that the task asks for, as its wave."""
    with wave.open(str(rom_task("extract_audio") / "reference.wav")) as sound:
        width, channels = sound.getsampwidth(), sound.getnchannels()
        data = sound.readframes(sound.getnframes())
    step = width * channels
    samples = [
        int.from_bytes(data[n : n + width], "little", signed=width > 1) for n in range(0, len(data), step)
    ]
    middle = 0 if width > 1 else 128
    most = max(abs(sample - middle) for sample in samples) or 1
    sheet = Image.new("RGB", (960, 600), (18, 40, 42))
    pen = ImageDraw.Draw(sheet)
    for x in range(0, 960, 6):
        part = samples[len(samples) * x // 960 : max(1, len(samples) * (x + 6) // 960)]
        high = max(abs(sample - middle) for sample in part) * 270 // most
        pen.rectangle((x, 300 - high - 2, x + 3, 300 + high + 2), fill=(255, 200, 87))
    return sheet


def wood_page(game: Any) -> str:
    film = {"schema": "wickerwood-walk/1", "views": [module(WOOD / "environment" / "web", "view").view(game)],
            "picks": [], "result": game.phase if game.phase in ("won", "lost") else "playing"}  # fmt: skip
    page: str = module(WOOD / "environment" / "web", "walk_page").build_page(json.dumps(film).encode())
    return page


def through_the_wood(folder: Path) -> Image.Image:
    """The way through the wood of the task, as it looks at the start."""
    rules = module(WOOD / "derived_tasks" / "through_the_wood" / "task" / "shared", "through_the_wood_rules")
    game = module(WOOD / "environment", "wickerwood.engine").Game(rules.SEED)
    return Image.open(shoot(wood_page(game), folder / "map.png"))


def best_line(folder: Path) -> Image.Image:
    """The start of the last of the six fights."""
    task = WOOD / "derived_tasks" / "best_line" / "task"
    fight = json.loads((task / "shared" / "fights.json").read_text("utf-8"))["fights"][5]
    game = module(task / "verifier", "line_verify").set_up(fight)
    return Image.open(shoot(wood_page(game), folder / "fight.png", size=(1240, 775)))


def build_the_walker(folder: Path) -> Image.Image:
    """Four moments of a wood that the trained solution wins. It is seed 1, not one of the hidden ones."""
    task = WOOD / "derived_tasks" / "build_the_walker" / "task"
    observe = module(task / "shared", "watching").observe
    bot = module(task / "solution" / "bot", "bot").Bot()
    game = module(WOOD / "environment", "wickerwood.engine").Game(1)
    moments: dict[str, Any] = {}
    while game.phase not in ("won", "lost"):
        boss = game.phase == "fight" and game.floor == 20
        name = "boss" if boss else game.phase
        # The first map and boss, but a later market or reward, where there is more to see.
        if name not in moments or name in ("market", "reward"):
            moments[name] = game.copy()
        game.pick(game.options()[bot.act(observe(game)) - 1])
    if game.phase != "won":
        raise RuntimeError("the solution lost this wood")
    moments["won"] = game
    size = (1160, 725)
    chosen = ("map", "reward", "boss", "won")
    return grid([shoot(wood_page(moments[n]), folder / f"{n}.png", size=size) for n in chosen], 2)


def halfway_bot(folder: Path) -> Image.Image:
    """The example bot of the task in the wood of seed 1, in the last turn of the fight that it loses."""
    cards = module(WOOD / "environment", "wickerwood.cards")
    sys.modules["cards"] = cards  # beside the bot, as in the agent's workspace
    task = WOOD / "derived_tasks" / "halfway_bot" / "task"
    observe = module(task / "shared", "watching").observe
    bot = module(task / "workspace" / "bot", "bot").Bot()
    game = last = module(WOOD / "environment", "wickerwood.engine").Game(1)
    turn = None
    while game.phase != "lost":
        if game.fight and (game.floor, game.fight.turn) != turn:
            turn, last = (game.floor, game.fight.turn), game.copy()
        game.pick(game.options()[bot.act(observe(game)) - 1])
    return Image.open(shoot(wood_page(last), folder / "last.png", size=(1160, 725)))


def help_a_stranger(folder: Path) -> Image.Image:
    """The reference partner strikes while the open stranger that always holds has its hands on the root."""
    task = ROOT / "derived_tasks" / "help_a_stranger" / "task"
    strangers = module(task / "shared", "strangers")
    bot = module(task / "solution" / "bot", "bot").Bot()
    game, stranger = strangers.begin(1), strangers.Holder(1)
    film = module(ROOT / "environment", "deeproot.film").Recorder(game)
    at = 0
    while not strangers.over(game):
        acts = bot.act(game.observe(0)), stranger.act(game.observe(1))
        for player, act in enumerate(acts):
            game.step(act["name"], act.get("args"), player)
        film.frame()
        if acts[0]["name"] == "attack" and acts[1]["name"] == "hold" and game.boss and not at:
            at = game.step_count
    script = f"""(() => {{
      deeproot.timeline.together = () => true;
      deeproot.seek(deeproot.timeline.second({at}));
      deeproot.draw(1);
    }})()"""
    page = film_page(film.film())
    return Image.open(shoot(page, folder / "fight.png", "still&sharp&motion&bare", script))


def safe_till_dawn(folder: Path) -> Image.Image:
    """One moment of one night: on the left the bot as the agent gets it, on the right the repaired one."""
    task = ROOT / "derived_tasks" / "safe_till_dawn"
    page = module(task / "watch", "page")
    halves = []
    for name in ("workspace", "solution"):
        film, _ = page.night(1, page.load(task / "task" / name / "bot").act)
        script = f"({CUT})(148)"  # the first blow
        out = shoot(
            film_page(film), folder / f"{name}.png", "still&sharp&motion&bare&every", script, (500, 610)
        )
        halves.append(Image.open(out).convert("RGB"))
    both = Image.new("RGB", (2 * halves[0].width + 16, halves[0].height), (18, 16, 30))
    both.paste(halves[0], (0, 0))
    both.paste(halves[1], (halves[0].width + 16, 0))
    return both


def worm_life() -> tuple[Json, int]:
    """The first open life in which the reference solution gets a bite with every joint well, and when."""
    task = ROOT / "derived_tasks" / "teach_a_worm" / "task"
    world = module(task / "shared", "crawl")
    numbers = json.loads((task / "solution" / "numbers.json").read_text(encoding="utf-8"))
    for seed in itertools.count(1):
        track: list[Any] = []
        world.crawl(numbers, seed, track)
        if track[0][7] == world.JOINTS and track[-1][6]:
            break
    steps = [{"body": world.shape(*step[:4]), "food": step[4:6], "eaten": step[6]} for step in track]
    return {"limp": world.JOINTS, "steps": steps}, next(n for n, step in enumerate(steps) if step["eaten"])


def burrow(life: Json) -> str:
    """A page with the worm in its soil, as `worm.js` draws it. `burrow.draw(at, dt, time)` shows a step."""
    draw = (ROOT / "derived_tasks" / "teach_a_worm" / "watch" / "worm.js").read_text(encoding="utf-8")
    return (
        "<style>body { margin: 0 }</style><canvas data-plain width=960 height=600></canvas>"
        f"<script>{draw}\nconst canvas = document.querySelector('canvas');"
        "const burrow = new Worm.Burrow(canvas, { scale: 58, fixed: true });"
        f"burrow.show({json.dumps(life)});</script>"
    )


def teach_a_worm(folder: Path) -> Image.Image:
    """The reference solution on its way to a bite."""
    life, bite = worm_life()
    return Image.open(
        shoot(burrow(life), folder / "worm.png", "", f"burrow.draw({bite - 25}, 0, 1)", (960, 600))
    )


def two_walkers(folder: Path) -> Image.Image:
    """The reference solution in the page that shows both players."""
    task = WOOD / "derived_tasks" / "two_walkers"
    page = module(task / "watch", "page")
    turns: list[list[Json]] = [[], []]
    for entry in calls(task):
        if entry["tool"] in ("speak", "play"):
            turns[entry["player"]].append({"tool": entry["tool"], **entry["arguments"]})
    _, moments = page.story(turns)
    at = next(n for n, now in enumerate(moments) if now["moment"] == "keeper")
    html = page.page(moments, "The reference solution: two programs")
    return Image.open(shoot(html, folder / "two.png", "", f"show({at})", (1120, 700)))


def strange_island(folder: Path) -> Image.Image:
    """The solution's first try at an ingot on open island 4, in the page with the notebook."""
    task = ROOT / "derived_tasks" / "strange_island"
    html = module(task / "watch", "page").life(4, task / "task" / "solution" / "bot")
    script = """document.getElementById("opening").hidden = true;
      const { timeline, film } = deeproot, note = TOLD.notes.find((n) => n.craft === "ingot").step;
      deeproot.seek(timeline.second(note)); notebook.show(note); deeproot.draw(1);
      document.getElementById("found-out").style.cssText = "opacity: 1; transition: none";"""
    return Image.open(shoot(html, folder / "island.png", "still&motion", script, (1120, 700)))


TASKS = [first_night, build_the_bot, fix_the_bot, night_bot, safe_till_dawn, help_a_stranger,
         teach_a_worm, where_was_this, what_went_wrong, draw_the_world,
         down_to_the_roots, two_bots_one_world, twelve_wells, strange_worms, predict_the_board,
         extract_first_frame, extract_sprites, extract_audio,
         through_the_wood, best_line, two_walkers, halfway_bot, build_the_walker, strange_island]  # fmt: skip


def deeproot(folder: Path) -> Image.Image:
    """The end of the first film: the tree blooms."""
    film = json.loads((ROOT / "environment" / "films" / "first_win.json").read_text("utf-8"))
    script = "deeproot.seek(deeproot.timeline.length - 4); deeproot.draw(1)"
    return Image.open(shoot(film_page(film), folder / "tree.png", "still&sharp&motion&bare", script))


def wickerwood(folder: Path) -> Image.Image:
    """The last fight of the first film."""
    page = module(WOOD / "environment" / "web", "walk_page")
    film = page.read_walk((WOOD / "environment" / "films" / "first_walk.json.gz").read_bytes())
    at = next(n for n, view in enumerate(film["views"]) if view["fight"] and view["floor"] == 20)
    html = page.build_page(json.dumps(film).encode())
    return Image.open(shoot(html, folder / "fight.png", f"at={at}", "", (1160, 725)))


def carrot_count_sheep_level_1(folder: Path) -> Image.Image:
    """Four agents halfway through the level they won, without the walls above and below."""
    sys.path.insert(0, str(GAMES / "carrot_count_sheep_level_1" / "environment"))
    draw = importlib.import_module("carrot_count_sheep.render").draw
    runs = GAMES / "carrot_count_sheep_level_1" / "derived_tasks" / "multi_agent_4p" / "rollouts"
    steps = json.loads(next(runs.glob("claude-opus-5-6/*/replay.json")).read_text(encoding="utf-8"))["steps"]
    board = draw(steps[len(steps) // 2]["state"]).convert("RGB")
    tile = board.width // 8
    return board.crop((0, tile, 8 * tile, 6 * tile))


def dendrology_battle(folder: Path) -> Image.Image:
    """The last choice of the battle that Opus won with the state in view, its edges drawn out to fit."""
    runs = GAMES / "dendrology_battle" / "derived_tasks" / "play_with_state" / "rollouts" / "claude-opus-5-6"
    frames = sorted(p for p in runs.glob("*/frames/*.png") if "_" not in p.stem)
    screen = Image.open(frames[-2]).convert("RGB")
    width, height = screen.height * 8 // 5, screen.height
    side = (width - screen.width) // 2
    wide = Image.new("RGB", (width, height))
    wide.paste(screen.crop((0, 0, 1, height)).resize((side, height)), (0, 0))
    wide.paste(
        screen.crop((screen.width - 1, 0, screen.width, height)).resize((side, height)), (width - side, 0)
    )
    wide.paste(screen, (side, 0))
    return wide.resize((width * 4, height * 4), Image.Resampling.NEAREST)


POSTERS = [deeproot, wickerwood, carrot_count_sheep_level_1, dendrology_battle]


def main() -> None:
    shared = ROOT / "derived_tasks" / "first_night" / "task" / "shared"
    sys.path[:0] = [str(p) for p in (REPOSITORY, ROOT / "environment", WOOD / "environment", shared)]
    wanted = sys.argv[1:] or [task.__name__ for task in (*TASKS, *POSTERS)]
    for task in TASKS:
        if task.__name__ in wanted:
            with tempfile.TemporaryDirectory() as folder:
                save(task(Path(folder)), task.__name__)
            print(task.__name__)
    for game in POSTERS:
        if game.__name__ in wanted:
            with tempfile.TemporaryDirectory() as folder:
                poster = game(Path(folder)).convert("RGB").resize((1000, 625), Image.Resampling.LANCZOS)
            poster.save(GAMES / game.__name__ / "poster.jpg", quality=84, optimize=True)
            print(game.__name__)


if __name__ == "__main__":
    main()
