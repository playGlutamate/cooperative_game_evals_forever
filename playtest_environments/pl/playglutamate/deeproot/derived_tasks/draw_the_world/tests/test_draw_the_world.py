"""The grader without Docker: a stand-in for the jail runs the painters in this process."""

import base64
import gzip
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
TASK = HERE / "task"
EXAMPLES = TASK / "workspace" / "examples"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


Painter = load("draw_the_world_solution", TASK / "solution" / "painter" / "painter.py").Painter
SecondPainter = load("draw_the_world_second", Path(__file__).with_name("second_painter.py")).SecondPainter


@pytest.fixture(scope="module")
def verify():
    """`verify.py` imports `jail` by that name, which other tasks use too, so the name is given back."""
    before = sys.modules.pop("jail", None)
    load("jail", TASK / "verifier" / "jail.py")
    load("truth", TASK / "verifier" / "truth.py")
    module = load("draw_the_world_verify", TASK / "verifier" / "verify.py")
    del sys.modules["jail"], sys.modules["truth"]
    if before:
        sys.modules["jail"] = before
    return module


def read(folder, world, cameras):
    data = json.loads(gzip.decompress((folder / world).read_bytes()))
    return data, json.loads((folder / cameras).read_text())


def worlds():
    yield from (read(EXAMPLES / f"world_{x}", "world.json.gz", "cameras.json") for x in "ab")
    yield from (
        read(TASK / "verifier" / "hidden", f"world_{n}.json.gz", f"cameras_{n}.json") for n in range(1, 5)
    )


WORLDS = list(worlds())
SMALL = {"width": 80, "height": 50}


@pytest.fixture
def score(verify, monkeypatch, tmp_path):
    """Runs `make(world)` as the painter. `started` counts the processes there would have been."""

    def run(make, world=None, cameras=None):
        started = []

        class Program:
            def __init__(self):
                started.append(self)
                self.draw = None

            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

            def ask(self, question, seconds):
                if self.draw is None:
                    self.draw = make(json.loads(question))
                    return b"ready"
                return base64.b64encode(self.draw(json.loads(question)))

        monkeypatch.setattr(verify, "Program", Program)
        monkeypatch.setattr(verify, "VERDICT", tmp_path)
        whole, places = WORLDS[2]
        shares, problems = verify.draw_world(world or whole, cameras or [p | SMALL for p in places])
        return shares, problems, len(started)

    return run


@pytest.mark.parametrize("number", range(6))
def test_two_painters_agree_on_every_pixel(number):
    """The second one was written from the instruction, so the instruction is enough for full marks."""
    world, cameras = WORLDS[number]
    first, second = Painter(world), SecondPainter(world)
    for camera in cameras:
        assert np.array_equal(first.draw(camera | SMALL), np.array(second.draw(camera | SMALL)))


@pytest.mark.parametrize("letter", "ab")
def test_the_example_pictures_follow_the_rule(letter):
    folder = EXAMPLES / f"world_{letter}"
    world, cameras = read(folder, "world.json.gz", "cameras.json")
    painter = Painter(world)
    for n, camera in enumerate(cameras, 1):
        with Image.open(folder / f"picture_{n}.png") as image:
            assert np.array_equal(np.asarray(image), painter.draw(camera))


def tiny(blocks, size=(3, 3, 3)):
    """A small world from {cell: name}."""
    names = ["air", *sorted(set(blocks.values()))]
    wide, tall, deep = size
    cells = [
        names.index(blocks.get((x, y, z), "air"))
        for y in range(tall)
        for z in range(deep)
        for x in range(wide)
    ]
    return {"size": dict(zip("xyz", size, strict=True)), "palette": names, "blocks": [[c, 1] for c in cells]}


LOOK_DOWN = {"x": 1.5, "y": 6.3, "z": 1.5, "yaw": 10, "pitch": -89, "fov": 40, "sun": [0.1, 1, 0.2]} | SMALL


def middle(world, **changes):
    camera = LOOK_DOWN | changes
    picture, slow = Painter(world).draw(camera), SecondPainter(world)
    seen = tuple(int(c) for c in picture[25, 40])
    assert seen == slow.pixel(camera, 40, 25)
    return seen


def test_light_shadow_lamps_and_water_by_hand():
    snow = {(x, 0, z): "snow" for x in range(3) for z in range(3)}
    # In the sun and under the open sky the light is 0.25 + 0.2 + 0.55 = 1, and nothing is hazy so near.
    assert middle(tiny(snow)) == (242, 246, 251)
    # The sun is below the ground: only 0.45 is left.
    assert middle(tiny(snow), sun=[0.1, -1, 0.2]) == (109, 111, 113)
    # A lamp two steps away gives 12/15 of 0.6 more.
    lit = tiny(snow | {(0, 1, 0): "torch"})
    assert middle(lit, sun=[0.1, -1, 0.2]) == (225, 229, 233)
    # One block of water in between: an eighth of the way to its colour, or a hair more, as the ray slants.
    wet = middle(tiny(snow | {(1, 1, 1): "water"}))
    assert wet == pytest.approx(
        [a + (b - a) / 8 for a, b in zip((242, 246, 251), (38, 98, 142), strict=True)], abs=1
    )


def test_the_reference_gets_full_marks(verify, score):
    shares, problems, started = score(lambda world: lambda camera: Painter(world).draw(camera).tobytes())
    assert (shares, problems, started) == ([1.0] * 5, [], 1)
    verdict = verify.summarise(shares * 4, problems)
    assert (verdict.passed, verdict.reward) == (True, 1.0)


def test_eighteen_pictures_are_needed(verify):
    assert verify.summarise([0.98] * 18 + [0.0] * 2, []).passed
    assert not verify.summarise([0.98] * 17 + [0.979] * 3, []).passed


def test_a_failed_picture_costs_only_itself(verify, score):
    def make(world):
        painter = Painter(world)

        def draw(camera):
            if camera["pitch"] == WORLDS[2][1][1]["pitch"]:
                raise verify.Stopped("out of time")
            return painter.draw(camera).tobytes()

        return draw

    shares, problems, started = score(make)
    assert shares == [1.0, 0.0, 1.0, 1.0, 1.0]
    assert (problems, started) == (["out of time"], 2)


def test_a_painter_that_never_gets_ready_scores_nothing(verify, score):
    def make(world):
        raise verify.Stopped("it stopped: ImportError")

    assert score(make) == ([0.0] * 5, ["it stopped: ImportError"] * 5, 1)


@pytest.mark.parametrize("answer", [b"", b"!!!", b"AAAA", b"\xff" * 9, base64.b64encode(b"x" * 11999)])
def test_what_is_no_picture_has_no_right_pixels(verify, answer):
    assert verify.right(answer, np.zeros((50, 80, 3), np.uint8)) == 0.0


def test_a_pixel_may_be_three_off_but_not_four(verify):
    truth = np.full((50, 80, 3), 100, np.uint8)
    assert verify.right(base64.b64encode((truth + 3).tobytes()), truth) == 1.0
    assert verify.right(base64.b64encode((truth - 4).tobytes()), truth) == 0.0
    # Bytes must not wrap around from 0 to 255.
    assert verify.right(base64.b64encode(bytes([255]) * 12000), np.zeros((50, 80, 3), np.uint8)) == 0.0


def test_shortcuts_stay_far_from_passing():
    """At a smaller size, to be quick. `make/shortcuts.py` has the numbers of the README."""
    shortcuts = load("draw_the_world_shortcuts", HERE / "make" / "shortcuts.py")
    pictures = [(w, c | SMALL) for w, cameras in shortcuts.hidden() for c in cameras]
    truths = [shortcuts.Painter(w).draw(c) for w, c in pictures]

    def shares(kind):
        return [shortcuts.right(kind(w).draw(c), t) for (w, c), t in zip(pictures, truths, strict=True)]

    for kind in (shortcuts.SkyOnly, shortcuts.SkyAndGround):
        assert np.mean(shares(kind)) < 0.35
    for kind in (shortcuts.NoShadows, shortcuts.NoLamps, shortcuts.NoWater, shortcuts.NoOpen):
        assert sum(share >= 0.98 for share in shares(kind)) < 18


def test_files_that_must_be_the_same_are_the_same():
    solution = TASK / "solution" / "painter"
    assert (TASK / "verifier" / "truth.py").read_text() == (solution / "painter.py").read_text()
    looks = (TASK / "workspace" / "blocks.json").read_text()
    assert looks == (TASK / "verifier" / "blocks.json").read_text() == (solution / "blocks.json").read_text()


def test_the_agent_gets_neither_the_rule_in_code_nor_the_hidden_worlds():
    lines = (TASK / "workspace" / "Dockerfile").read_text().splitlines()
    base = "playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/task/workspace/"
    copied = [line.split()[1] for line in lines if line.startswith("COPY")]
    assert copied == [base + "blocks.json", base + "examples/", base + "painter/"]
    shown = {json.dumps(world) for world, _ in WORLDS[:2]}
    assert not shown & {json.dumps(world) for world, _ in WORLDS[2:]}


def test_what_was_drawn_is_kept_as_it_was(verify, score, tmp_path):
    world, places = WORLDS[2]
    truth = Painter(world)
    noise = np.random.default_rng(1).integers(0, 255, (400, 640, 3), np.uint8)
    answers = [truth.draw(places[0] | SMALL).tobytes(), b"too short"]
    score(lambda _: lambda camera: answers.pop(0), cameras=[p | SMALL for p in places[:2]])
    kept = sorted((tmp_path / "shown").iterdir())
    assert [file.name for file in kept] == ["picture_01.png"]
    with Image.open(kept[0]) as image:
        assert np.array_equal(np.asarray(image), truth.draw(places[0] | SMALL))
    # A picture that hardly packs is kept at half its size.
    verify.keep(verify.base64.b64encode(noise.tobytes()), noise.shape, 7)
    with Image.open(tmp_path / "shown" / "picture_07.png") as image:
        assert np.array_equal(np.asarray(image), noise[::2, ::2])


def test_a_painter_that_closes_its_pipes_and_runs_on_only_loses(verify):
    """The process that ends too late used to stop the grader itself."""

    class Undead:
        def wait(self, seconds):
            raise subprocess.TimeoutExpired("painter", seconds)

    program = object.__new__(verify.Program)
    program._process = Undead()
    assert "went on running" in program._last_words()
