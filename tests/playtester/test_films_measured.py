"""What `playtester watch` measures, on small films that each test makes for itself."""

import json
import math
import random
import shutil
import subprocess
import wave
from array import array
from collections.abc import Callable
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from playtester.cli import run
from playtester.errors import PlaytesterError
from playtester.films import media
from playtester.films.facts import Facts
from playtester.films.measure import measure
from playtester.films.picture import Box
from playtester.films.sheets import write
from playtester.films.sound import accents, together

needs_ffmpeg = pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg is not installed"
)
FPS = 30
SIZE = (180, 320)
RATE = 48000
GREEN = (60, 160, 70)
Draw = Callable[[ImageDraw.ImageDraw, float], None]


def _ffmpeg(*words: str, data: bytes | None = None) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *words], input=data, check=True)


def _film(folder: Path, draw: Draw, seconds: float, sound: Callable[[float], float] | None = None) -> Path:
    """`draw` paints what is seen at a time on a green field, and `sound` is the wave then, from -1 to 1."""
    pictures = bytearray()
    for n in range(round(seconds * FPS)):
        picture = Image.new("RGB", SIZE, GREEN)
        draw(ImageDraw.Draw(picture), n / FPS)
        pictures += picture.tobytes()
    out = folder / "film.mp4"
    words = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE[0]}x{SIZE[1]}", "-r", str(FPS), "-i", "-"]
    if sound:
        with wave.open(str(folder / "sound.wav"), "wb") as file:
            file.setparams((1, 2, RATE, 0, "NONE", ""))
            file.writeframes(
                array("h", (round(32000 * sound(n / RATE)) for n in range(round(seconds * RATE)))).tobytes()
            )
        words += ["-i", str(folder / "sound.wav")]
    # These two encoders are a part of every ffmpeg.
    _ffmpeg(*words, "-c:v", "mpeg4", "-q:v", "2", "-c:a", "aac", str(out), data=bytes(pictures))
    return out


def _ball(draw: ImageDraw.ImageDraw, x: float, y: float) -> None:
    draw.ellipse((x - 12, y - 12, x + 12, y + 12), fill="white")


def _tone(t: float, pitch: float = 440, loud: float = 0.3) -> float:
    return loud * math.sin(math.tau * pitch * t)


def _spans(spans: tuple) -> list[tuple[float, float]]:
    return [(span.start, span.end) for span in spans]


@needs_ffmpeg
def test_when_it_moves_and_when_it_stands_still(tmp_path: Path) -> None:
    """The ball waits for a second, moves for a second and waits again."""

    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        _ball(on, 40 + 90 * min(1, max(0, t - 1)), 160)

    facts = measure(_film(tmp_path, draw, 3))
    assert (facts.video.width, facts.video.height, facts.video.fps, facts.video.frames) == (180, 320, 30, 90)
    assert facts.video.seconds == pytest.approx(3, abs=0.05)
    assert facts.motion.first_movement_at == pytest.approx(1, abs=0.1)
    assert facts.motion.first_big_movement_at is None, "the ball is small"
    [before, after] = _spans(facts.motion.still)
    assert before == pytest.approx((0, 1), abs=0.1)
    assert after == pytest.approx((2, 3), abs=0.1)
    assert facts.motion.share_still == pytest.approx(0.67, abs=0.05)
    assert [moment.movement > 0.002 for moment in facts.timeline] == [False, False, True, True, False, False]
    assert facts.cuts == ()
    assert facts.sound is None
    assert facts.loop.level_change_db is None


@needs_ffmpeg
def test_a_frozen_film_never_moves(tmp_path: Path) -> None:
    facts = measure(_film(tmp_path, lambda on, t: _ball(on, 90, 160), 1))
    assert facts.motion.first_movement_at is None
    assert facts.motion.share_still == 1
    assert facts.loop.changes == 0
    assert facts.loop.usual_step is None and facts.loop.ratio is None


@needs_ffmpeg
def test_a_slow_drift_is_not_still(tmp_path: Path) -> None:
    """From one picture to the next hardly anything changes, and yet it never stands still."""

    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        on.rectangle((0, 0, 20 + 12 * t, 320), fill="white")

    facts = measure(_film(tmp_path, draw, 2))
    assert facts.motion.still == ()


@needs_ffmpeg
def test_light_and_colour(tmp_path: Path) -> None:
    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        on.rectangle((0, 0, *SIZE), fill="red" if t < 0.5 else "white")

    red, white = measure(_film(tmp_path, draw, 1)).timeline
    assert red.colourfulness > 0.9 > 0.1 > white.colourfulness
    assert white.brightness > 0.95 > 0.4 > red.brightness
    assert red.colour.startswith("#f")
    assert white.colour[1:] >= "fa"


@needs_ffmpeg
def test_cuts_but_no_flash_and_no_moving_thing(tmp_path: Path) -> None:
    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        if 1 <= t < 2:
            on.rectangle((0, 0, *SIZE), fill="navy")
            on.polygon(((20, 100), (90, 30), (160, 100)), fill="orange")
            on.rectangle((30, 100, 150, 290), fill="brown")
            return
        if 2.5 <= t < 2.6:
            on.rectangle((0, 0, *SIZE), fill="white")
        _ball(on, 30 + 40 * t, 160)

    facts = measure(_film(tmp_path, draw, 3))
    assert [cut.at for cut in facts.cuts] == pytest.approx([1, 2], abs=0.05)


@needs_ffmpeg
def test_a_light_that_goes_on_is_no_cut(tmp_path: Path) -> None:
    """All of the picture changes at once, and all outlines stay."""

    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        light = 1.0 if t >= 1 else 0.3
        on.rectangle((0, 0, *SIZE), fill=tuple(round(light * value) for value in GREEN))
        for x, y in ((40, 60), (120, 90), (60, 200), (140, 260)):
            on.ellipse((x - 20, y - 20, x + 20, y + 20), fill=(round(255 * light),) * 3)

    facts = measure(_film(tmp_path, draw, 2))
    assert facts.motion.first_big_movement_at == pytest.approx(1, abs=0.05)
    assert facts.cuts == ()


def _hills(on: ImageDraw.ImageDraw, larger: float = 1.0, left: float = 0.0) -> None:
    """A place with outlines everywhere, as a camera nearer to it or further to the side sees it."""
    dice = random.Random(3)
    for _ in range(60):
        x, y, wide = dice.uniform(0, 180), dice.uniform(0, 320), dice.uniform(5, 14)
        box = [larger * value for value in (x - wide - left, y - wide, x + wide - left, y + wide)]
        on.ellipse(box, fill=(30, 90, 40), outline="black", width=2)


@needs_ffmpeg
def test_something_large_that_lands_is_no_cut(tmp_path: Path) -> None:
    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        _hills(on)
        top = 110 if t >= 1 else -40
        on.rectangle((15, top, 165, top + 120), fill="khaki", outline="black", width=4)

    assert measure(_film(tmp_path, draw, 2)).cuts == ()


@needs_ffmpeg
def test_a_camera_that_jumps_in_the_same_place_is_a_cut(tmp_path: Path) -> None:
    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        _hills(on, *((1.4, 20.0) if t >= 1 else ()))

    assert [cut.at for cut in measure(_film(tmp_path, draw, 2)).cuts] == pytest.approx([1], abs=0.05)


@needs_ffmpeg
def test_how_the_end_meets_the_start(tmp_path: Path) -> None:
    def round_and_round(on: ImageDraw.ImageDraw, t: float) -> None:
        _ball(on, 90 + 50 * math.cos(math.pi * t), 160 + 50 * math.sin(math.pi * t))

    def away(on: ImageDraw.ImageDraw, t: float) -> None:
        _ball(on, 20 + 65 * t, 160)

    circle = measure(_film(tmp_path, round_and_round, 2)).loop
    line = measure(_film(tmp_path, away, 2)).loop
    assert circle.ratio is not None and circle.ratio < 1.5
    assert line.ratio is not None and line.ratio > 2 * circle.ratio


@needs_ffmpeg
def test_what_lies_under_the_buttons(tmp_path: Path) -> None:
    """The ball moves in the lower half only."""
    film = _film(tmp_path, lambda on, t: _ball(on, 40 + 90 * t, 260), 1)
    boxes = [Box("top", 0, 0, 1, 0.5), Box("low", 0, 0.5, 0.5, 0.5), Box("low", 0.5, 0.5, 0.5, 0.5)]
    top, low, together = measure(film, covered=boxes).covered
    assert (top.name, low.name, together.name) == ("top", "low", "all")
    assert (top.share_of_picture, low.share_of_picture, together.share_of_picture) == (0.5, 0.5, 1)
    assert (top.share_of_movement, low.share_of_movement) == (0, 1)
    assert low.share_of_detail is not None and low.share_of_detail > 0.95


@pytest.mark.parametrize("numbers", [(-0.1, 0, 1, 1), (0.5, 0, 0.6, 1), (0, 0, 0, 1), (0, 0, 1080, 200)])
def test_an_area_outside_the_picture_is_refused(numbers: tuple) -> None:
    with pytest.raises(PlaytesterError, match="not inside the picture"):
        Box("buttons", *numbers)


@needs_ffmpeg
def test_loudness(tmp_path: Path) -> None:
    """A sine with a peak of 0.3 x 32000/32768 has its peak at -10.7 dB. In one channel, its loudness is
    about the same as its power, -13.7 dB."""

    def sound(t: float) -> float:
        # Without a soft start and end, AAC itself adds a peak there.
        return _tone(t, 997) * min(1, 20 * t, 20 * (3 - t))

    sound_facts = measure(_film(tmp_path, lambda on, t: None, 3, sound)).sound
    assert sound_facts is not None
    assert sound_facts.true_peak_dbtp == pytest.approx(-10.7, abs=0.5)
    assert sound_facts.integrated_lufs == pytest.approx(-13.7, abs=1)
    assert sound_facts.silences == ()


@needs_ffmpeg
def test_silence(tmp_path: Path) -> None:
    film = _film(tmp_path, lambda on, t: None, 3, lambda t: 0 if 1 <= t < 2 else _tone(t))
    sound_facts = measure(film).sound
    assert sound_facts is not None
    [silence] = _spans(sound_facts.silences)
    assert silence == pytest.approx((1, 2), abs=0.06)
    assert sound_facts.share_silent == pytest.approx(0.33, abs=0.03)


@needs_ffmpeg
def test_a_silent_track_has_no_loudness(tmp_path: Path) -> None:
    sound = measure(_film(tmp_path, lambda on, t: None, 1, lambda t: 0)).sound
    assert sound is not None
    assert sound.integrated_lufs is None and sound.true_peak_dbtp is None
    assert sound.share_silent == 1
    assert sound.onsets == () and sound.on_movement is None


@needs_ffmpeg
def test_sounds_that_land_on_movement_and_sounds_that_do_not(tmp_path: Path) -> None:
    """The ball jumps at 1 and at 2 seconds. Under it lies a deep hum."""

    def draw(on: ImageDraw.ImageDraw, t: float) -> None:
        _ball(on, 40 + 50 * int(t), 160)

    def clicks_at(*times: float) -> Callable[[float], float]:
        def sound(t: float) -> float:
            click = sum(_tone(t - at, 4000) * math.exp(-30 * (t - at)) for at in times if t >= at)
            return _tone(t, 80, 0.2) + click

        return sound

    hits = measure(_film(tmp_path, draw, 3, clicks_at(1, 2))).sound
    misses = measure(_film(tmp_path, draw, 3, clicks_at(0.5, 1.5))).sound
    assert hits is not None and misses is not None
    # The hum itself begins at 0.
    assert [at for at in hits.onsets if at > 0.1] == pytest.approx([1, 2], abs=0.04)
    assert [at for at in misses.onsets if at > 0.1] == pytest.approx([0.5, 1.5], abs=0.04)
    assert hits.on_movement is not None and hits.by_chance is not None
    assert hits.on_movement >= 0.66 > 0.3 > hits.by_chance
    assert misses.on_movement == 0


@needs_ffmpeg
def test_noise_that_goes_on_is_one_sound(tmp_path: Path) -> None:
    chance = random.Random(1)
    sound = measure(_film(tmp_path, lambda on, t: None, 2, lambda t: chance.uniform(-0.3, 0.3))).sound
    assert sound is not None
    assert [at for at in sound.onsets if at > 0.1] == []


def test_poses_at_seven_a_second_are_one_movement() -> None:
    """It starts at 1 s and stops at 3 s. In between, every fourth picture is a new one."""
    steps = [0.02 if 30 <= n < 90 and n % 4 == 2 else 0.0 for n in range(120)]
    assert accents(steps, 30) == pytest.approx([1, 3], abs=0.15)


def test_together_counts_what_chance_would_do() -> None:
    assert together([1.0, 2.0], [1.05, 1.1, 4.0], 10) == (0.5, 0.045)
    assert together([], [1.0], 10) == (None, None)
    assert together([1.0], [], 10) == (0.0, 0.0)


@needs_ffmpeg
def test_contact_sheets(tmp_path: Path) -> None:
    """The colour of the field says which second it is."""
    fields = ["red", "blue", "white"]
    film = _film(tmp_path, lambda on, t: on.rectangle((0, 0, *SIZE), fill=fields[int(t)]), 3)
    first, second = write(film, tmp_path / "new", times=[0.5, 1.5, 2.5], per_sheet=2, longest=400, prefix="a")
    assert (first.file, second.file) == ("a-1.jpg", "a-2.jpg")
    assert [(tile.number, tile.at) for sheet in (first, second) for tile in sheet.tiles] == [
        (1, 0.5), (2, 1.5), (3, 2.5),
    ]  # fmt: skip
    with Image.open(tmp_path / "new" / "a-1.jpg") as page:
        assert max(page.size) <= 400
        left = page.getpixel((page.width // 4, page.height // 2))
        right = page.getpixel((3 * page.width // 4, page.height // 2))
    assert left[0] > 200 > 60 > left[2]
    assert right[2] > 200 > 60 > right[0]


@needs_ffmpeg
def test_the_sheet_ends_with_the_last_picture_even_if_the_sound_is_longer(tmp_path: Path) -> None:
    film = _film(tmp_path, lambda on, t: _ball(on, 90, 160), 1, _tone)
    longer = tmp_path / "longer.mp4"
    _ffmpeg("-i", str(film), "-f", "lavfi", "-i", "sine=duration=1.5", "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", str(longer))  # fmt: skip
    [sheet] = write(longer, tmp_path)
    assert [tile.at for tile in sheet.tiles] == [0, 0.5, 1, 1.47]


@needs_ffmpeg
def test_a_film_from_a_phone_that_lies_on_its_side(tmp_path: Path) -> None:
    film = _film(tmp_path, lambda on, t: None, 0.2)
    turned = tmp_path / "turned.mp4"
    _ffmpeg("-display_rotation", "90", "-i", str(film), "-c", "copy", str(turned))
    facts = measure(turned)
    assert (facts.video.width, facts.video.height) == (320, 180)


@needs_ffmpeg
def test_a_film_that_does_not_say_how_long_it_is(tmp_path: Path) -> None:
    """A page that records itself writes such a file, and so does a pipe."""
    film, piped = _film(tmp_path, lambda on, t: _ball(on, 40 + 90 * t, 160), 1), tmp_path / "piped.mkv"
    with piped.open("wb") as out:
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-c", "copy", "-f", "matroska", "-"],
                       stdout=out, check=True)  # fmt: skip
    assert media.open_film(piped).seconds == pytest.approx(1, abs=0.05)


@needs_ffmpeg
@pytest.mark.parametrize("text", ["no film at all", "#EXTM3U\n#EXTINF:1,\nhttp://127.0.0.1:9/a.ts\n"])
def test_what_is_no_film_is_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / "film.mp4").write_text(text)
    with pytest.raises(PlaytesterError, match="is not a film"):
        measure(tmp_path / "film.mp4")


def test_a_missing_file_and_a_missing_ffmpeg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(PlaytesterError, match="there is no file"):
        measure(tmp_path / "film.mp4")
    (tmp_path / "film.mp4").touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(PlaytesterError, match="ffprobe is missing") as raised:
        measure(tmp_path / "film.mp4")
    assert "install ffmpeg" in raised.value.fix


@needs_ffmpeg
def test_the_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    film = str(_film(tmp_path, lambda on, t: _ball(on, 40 + 90 * t, 160), 1, _tone))
    out, sheets = tmp_path / "made" / "facts.json", tmp_path / "sheets"
    assert (
        run(["watch", film, "--covered", "buttons=0.8,0,0.2,1", "--sheets", str(sheets), "--out", str(out)])
        == 0
    )
    printed = capsys.readouterr().out
    assert "None of this is a measure of fun" in printed
    assert "buttons: 20% of the picture" in printed
    assert run(["watch", film, "--json"]) == 0
    facts = json.loads(capsys.readouterr().out)
    assert facts["schema"] == "playtester-film/1"
    assert set(facts) == set(Facts.__dataclass_fields__)
    kept = json.loads(out.read_text(encoding="utf-8"))
    assert kept["covered"][0]["name"] == "buttons"
    assert (sheets / kept["sheets"][0]["file"]).is_file()
    assert facts["file"] == kept["file"]


def test_a_covered_area_that_nobody_can_read(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["watch", "film.mp4", "--covered", "0,0,1,1"]) == 2
    assert "--covered buttons=0.85,0.4,0.15,0.5" in capsys.readouterr().err
