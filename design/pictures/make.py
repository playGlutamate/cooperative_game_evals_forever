"""Draw the posters and task pictures of the games that have no other way to get one.

    uv run python design/pictures/make.py [name ...]

They go to `<game>/poster.jpg` and `<task>/picture.jpg`, beside the README. Everything shown is real: a frame
of the game, or the task's own data. The art keeps the license of its game.
"""

from __future__ import annotations

import importlib
import json
import sys
import wave
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

REPOSITORY = Path(__file__).resolve().parents[2]
GAMES = REPOSITORY / "playtest_environments" / "pl" / "playglutamate"
MEDIA = REPOSITORY / "docs" / "media"
DENDROLOGY = GAMES / "dendrology_battle"
CARROT = GAMES / "carrot_count_sheep_level_1"
POSTER, PICTURE = (800, 500), (480, 300)
INK, GOLD, SOFT = "#0b0d12", "#ffd23f", "#3d4452"
BASIC_STEP = 49  # of 59: sheep 3 is in, and the other two are nearly there
SCALE = 2  # drawn larger, then shrunk, so that lines are smooth


def frame(file: Path, number: int) -> Image.Image:
    with Image.open(file) as film:
        film.seek(number)
        return film.convert("RGB")


def cut(picture: Image.Image, box: tuple[int, int, int, int], size: tuple[int, int]) -> Image.Image:
    return picture.crop(box).resize(size, Image.Resampling.LANCZOS)


def hush_poster() -> Image.Image:
    return cut(frame(MEDIA / "hush.webp", 26), (0, 0, 691, 432), POSTER)


def four_stations() -> Image.Image:
    return cut(frame(MEDIA / "hush.webp", 65), (272, 152, 720, 432), PICTURE)


def flights() -> list[tuple[Image.Image, Image.Image]]:
    """The levels as the reference solution leaves them, without the words in the corners, and their skies."""
    sys.path[:0] = [str(REPOSITORY), str(GAMES / "perihelion" / "environment")]
    render = importlib.import_module("perihelion.render")
    game = importlib.import_module("perihelion.env").PerihelionEnv()
    action = importlib.import_module("interfaces").Action
    render.draw_words = lambda *_: None
    solution = GAMES / "perihelion" / "derived_tasks" / "by_eye" / "task" / "solution" / "actions.json"
    pictures = []
    for number, call in enumerate(json.loads(solution.read_text(encoding="utf-8"))):
        if number:
            game.step(action("next"))
        game.step(action("launch", args=call["arguments"]))
        state = game.state()
        sky = render.sky(render.LEVELS[state["level"] - 1].name)
        pictures.append((render.render(state).convert("RGB"), sky.convert("RGB")))
    return pictures


def whole(picture: Image.Image, sky: Image.Image, size: tuple[int, int]) -> Image.Image:
    """All of a wide picture. Its empty sky, mirrored, fills the strips above and below."""
    height = picture.height * size[0] // picture.width
    scene = picture.resize((size[0], height), Image.Resampling.LANCZOS)
    strip, mirrored = (size[1] - height + 1) // 2, ImageOps.flip(sky.resize(scene.size))
    out = Image.new("RGB", size)
    out.paste(mirrored, (0, strip - height))
    out.paste(mirrored, (0, strip + height))
    out.paste(scene, (0, strip))
    return out


def perihelion_poster() -> Image.Image:
    return whole(*flights()[2], POSTER)


def by_eye() -> Image.Image:
    return whole(*flights()[1], PICTURE)


def port_to_gba() -> Image.Image:
    return cut(frame(MEDIA / "port_to_gba.gif", 6), (0, 10, 480, 310), PICTURE)


def cruel_level() -> Image.Image:
    board = frame(MEDIA / "cruel_level.gif", 170)
    out = Image.new("RGB", PICTURE, INK)
    width = PICTURE[1] * board.width // board.height
    out.paste(board.resize((width, PICTURE[1]), Image.Resampling.LANCZOS), ((PICTURE[0] - width) // 2, 0))
    return out


def basic_play_test() -> Image.Image:
    """A moment of the attempt that Opus won, without the walls above and below."""
    sys.path[:0] = [str(REPOSITORY), str(CARROT / "environment")]
    draw = importlib.import_module("carrot_count_sheep.render").draw
    runs = CARROT / "derived_tasks" / "basic_play_test" / "rollouts" / "claude-opus-5-6"
    replay = json.loads(next(runs.glob("*/replay.json")).read_text(encoding="utf-8"))
    board = draw(replay["steps"][BASIC_STEP - 1]["state"]).convert("RGB")
    tile = board.width // 8
    return cut(board, (0, tile, 8 * tile, 6 * tile), PICTURE)


def extract_audio() -> Image.Image:
    """The second of sound that the task asks for, as its loudest and quietest sample in each column."""
    task = DENDROLOGY / "derived_tasks" / "extract_audio" / "task"
    with wave.open(str(task / "verifier" / "reference.wav")) as sound:
        samples = sound.readframes(sound.getnframes())
        words = f"{sound.getnframes() / sound.getframerate():g} second, {len(samples):,} samples"
    out = Image.new("RGB", (PICTURE[0] * SCALE, PICTURE[1] * SCALE), INK)
    draw, centre, bar = ImageDraw.Draw(out), PICTURE[1] * SCALE // 2, 8
    loudest = max(abs(s - 128) for s in samples) or 1
    count = out.width // bar
    draw.line((0, centre, out.width, centre), fill=SOFT, width=2)
    for n in range(count):
        part = samples[len(samples) * n // count : len(samples) * (n + 1) // count]
        top, bottom = ((s - 128) / loudest * centre * 0.8 for s in (max(part), min(part)))
        draw.rectangle((n * bar + 1, centre - top - 1, n * bar + bar - 3, centre - bottom + 1), fill=GOLD)
    draw.text((28, out.height - 24), words, font=ImageFont.load_default(40), fill="#fbf8ef", anchor="ls")
    return out.resize(PICTURE, Image.Resampling.LANCZOS)


def extract_first_frame() -> Image.Image:
    """The bytes of the ROM on the left, and on the right the picture that they hold."""
    task = DENDROLOGY / "derived_tasks" / "extract_first_frame" / "task"
    with Image.open(task / "verifier" / "first_frame.png") as image:
        picture = image.convert("RGB").resize((480, 320), Image.Resampling.NEAREST).crop((0, 10, 480, 310))
    rom = (DENDROLOGY / "environment" / "rom" / "dendrology_battle.gba").read_bytes()
    text = Image.new("RGB", PICTURE, INK)
    draw, font = ImageDraw.Draw(text), ImageFont.load_default(13)
    for row in range(19):
        for column in range(20):
            byte = rom[0x200 + row * 20 + column]
            draw.text((6 + column * 24, 4 + row * 16), f"{byte:02x}", font=font, fill=GOLD if byte else SOFT)
    mask = Image.new("L", PICTURE, 0)
    ImageDraw.Draw(mask).polygon([(270, 0), (480, 0), (480, 300), (190, 300)], fill=255)
    text.paste(picture, (0, 0), mask)
    ImageDraw.Draw(text).line((270, 0, 190, 300), fill=GOLD, width=3)
    return text


def extract_sprites() -> Image.Image:
    folder = DENDROLOGY / "derived_tasks" / "extract_sprites" / "task" / "verifier" / "sprites"
    out = Image.new("RGB", PICTURE, INK)
    draw = ImageDraw.Draw(out)
    names = ("white_pine_front", "ginkgo_front", "white_pine_back", "ginkgo_back")
    for number, name in enumerate(names):
        left, top = 104 + number % 2 * 144, 14 + number // 2 * 144
        for y in range(8):
            for x in range(8):
                shade = "#1a1e28" if (x + y) % 2 else "#242a37"
                box = (left + x * 16, top + y * 16, left + x * 16 + 15, top + y * 16 + 15)
                draw.rectangle(box, fill=shade)
        with Image.open(folder / f"{name}.png") as image:
            sprite = image.convert("RGBA").resize((128, 128), Image.Resampling.NEAREST)
        out.paste(sprite, (left, top), sprite)
    return out


PLACES: dict[str, tuple[Callable[[], Image.Image], Path]] = {
    "hush": (hush_poster, GAMES / "hush" / "poster.jpg"),
    "perihelion": (perihelion_poster, GAMES / "perihelion" / "poster.jpg"),
    "four_stations": (four_stations, GAMES / "hush" / "derived_tasks" / "four_stations" / "picture.jpg"),
    "by_eye": (by_eye, GAMES / "perihelion" / "derived_tasks" / "by_eye" / "picture.jpg"),
    "basic_play_test": (basic_play_test, CARROT / "derived_tasks" / "basic_play_test" / "picture.jpg"),
    "cruel_level": (cruel_level, CARROT / "derived_tasks" / "cruel_level" / "picture.jpg"),
    "port_to_gba": (port_to_gba, CARROT / "derived_tasks" / "port_to_gba" / "picture.jpg"),
    "extract_audio": (extract_audio, DENDROLOGY / "derived_tasks" / "extract_audio" / "picture.jpg"),
    "extract_first_frame": (
        extract_first_frame,
        DENDROLOGY / "derived_tasks" / "extract_first_frame" / "picture.jpg",
    ),
    "extract_sprites": (extract_sprites, DENDROLOGY / "derived_tasks" / "extract_sprites" / "picture.jpg"),
}


def main(names: list[str]) -> None:
    for name in names or PLACES:
        draw, place = PLACES[name]
        draw().save(place, quality=88, optimize=True)
        print(f"wrote {place.relative_to(REPOSITORY)} ({place.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(sys.argv[1:])
