import gzip
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
TASK = HERE / "task"
STORED = json.loads((TASK / "verifier" / "truth.json").read_text())
TRUTH = {name: {key: place[key] for key in ("x", "z", "facing")} for name, place in STORED.items()}


def load(path):
    spec = importlib.util.spec_from_file_location(f"where_was_this_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


grader = load(TASK / "verifier" / "grade.py")


@pytest.fixture
def grade(tmp_path):
    def run(answer):
        text = answer if isinstance(answer, str) else json.dumps(answer)
        (tmp_path / "answer.json").write_text(text)
        return grader.grade(tmp_path)

    return run


def solution():
    return json.loads((TASK / "solution" / "solve.sh").read_text().split("'ANSWER'\n")[1].split("ANSWER")[0])


def test_the_reference_solution_is_the_truth(grade):
    assert solution() == TRUTH
    verdict = grade(solution())
    assert verdict.passed
    assert verdict.reward == 1.0


def test_near_misses_earn_part_of_the_reward(grade):
    beside = {
        name: place | {"x": place["x"] + 1, "facing": place["facing"] + 9} for name, place in TRUTH.items()
    }
    assert grade(beside).passed
    backwards = {name: place | {"facing": place["facing"] + 180} for name, place in TRUTH.items()}
    assert (grade(backwards).passed, grade(backwards).reward) == (False, 0.5)
    close = {name: place | {"z": place["z"] + 4} for name, place in TRUTH.items()}
    assert not grade(close).passed
    assert 0.5 < grade(close).reward < 0.7
    ten = dict(list(TRUTH.items())[:10])
    assert grade(ten).passed
    assert not grade(dict(list(ten.items())[:9])).passed


def test_a_turn_past_north_is_a_small_turn():
    truth = {"x": 5, "z": 5, "facing": 2}
    assert grader.score_photo({"x": 5, "z": 5, "facing": 355}, truth) == (1.0, True)
    assert grader.score_photo({"x": 5, "z": 5, "facing": 722}, truth) == (1.0, True)


@pytest.mark.parametrize(
    "answer",
    [
        "", "{", "[]", "null", "7", "[" * 60_000, "x" * 70_000, "{}",
        '{"photo_01": null}', '{"photo_01": {"x": "54", "z": 4, "facing": 211}}',
        '{"photo_01": {"x": true, "z": 4, "facing": 211}}', '{"photo_01": {"x": NaN, "z": 4, "facing": 211}}',
        '{"photo_01": {"x": 1e999, "z": 4, "facing": 211}}', '{"photo_01": {"x": 54, "z": 4}}',
    ],
)  # fmt: skip
def test_broken_answers_score_nothing(grade, answer):
    verdict = grade(answer)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


def test_missing_and_linked_answers_score_nothing(tmp_path):
    assert grader.grade(tmp_path).reward == 0.0
    (tmp_path / "answer.json").symlink_to(TASK / "verifier" / "truth.json")
    assert grader.grade(tmp_path).reward == 0.0


def test_guessing_does_not_pay(grade):
    rng = random.Random(1)

    def anywhere():
        return {"x": rng.randrange(64), "z": rng.randrange(64), "facing": rng.randrange(360)}

    rewards = [grade({name: anywhere() for name in TRUTH}).reward for _ in range(300)]
    assert sum(rewards) / len(rewards) < 0.02
    # One place for all twelve photos, at its very best.
    same = [
        grade({name: {"x": x, "z": z, "facing": f} for name in TRUTH}).reward
        for x in range(0, 64, 2)
        for z in range(0, 64, 2)
        for f in range(0, 360, 60)
    ]
    assert max(same) < 0.15


def test_the_agents_files_do_not_give_the_answer_away():
    files = sorted(
        p.relative_to(TASK / "workspace").as_posix() for p in (TASK / "workspace").rglob("*") if p.is_file()
    )
    photos = [f"photos/{name}.jpg" for name in TRUTH]
    assert files == ["Dockerfile", "map.png", *photos, "world.json.gz"]
    for name in photos:
        with Image.open(TASK / "workspace" / name) as image:
            assert image.size == (640, 400)
            assert not image.getexif()
            assert set(image.info) <= {"jfif", "jfif_version", "jfif_unit", "jfif_density"}
    with Image.open(TASK / "workspace" / "map.png") as image:
        assert not image.info
    packed = (TASK / "workspace" / "world.json.gz").read_bytes()
    assert packed[3] == 0, "the gzip header names no file"
    assert set(json.loads(gzip.decompress(packed))) == {"size", "palette", "blocks"}
    copied = re.findall(r"task/(\S+)", (TASK / "workspace" / "Dockerfile").read_text())
    assert all(path.startswith("workspace/") for path in copied)


def test_the_prompt_tells_the_truth_about_the_hours():
    prompt = (TASK / "instruction.md").read_text()
    hours = dict(re.findall(r"`(photo_\d\d)` \| (\d\d:\d\d)", prompt))
    assert hours == {n: f"{int(p['hour']):02}:{round(p['hour'] % 1 * 60):02}" for n, p in STORED.items()}


def test_every_camera_stands_where_the_prompt_says():
    sys.path.insert(0, str(HERE / "render"))
    solver = load(HERE / "solver" / "find_places.py")
    blocks, palette = solver.load_world()
    assert blocks.shape == (48, 64, 64)
    trees = {n for n in palette if "log" in n or "leaves" in n or "bush" in n}
    open_to_walk = solver.CLEAR | {"water", "glowcap", "ember"}
    for place in TRUTH.values():
        names = [palette[block] for block in blocks[:, place["z"], place["x"]]]
        ground = max(y for y, name in enumerate(names) if name not in trees | open_to_walk)
        assert not {"water", *trees} & set(names[ground + 1 : ground + 3])
