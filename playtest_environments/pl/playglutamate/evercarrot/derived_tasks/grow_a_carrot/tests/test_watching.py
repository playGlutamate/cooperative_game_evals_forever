"""The trainer in tiny rounds, and the pages that show an attempt and a training."""

import importlib
import json
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

TASK = Path(__file__).resolve().parents[1]
FOLDERS = [str(TASK / "training"), str(TASK / "watch"), str(TASK / "task" / "shared")]


def ours(name):
    """This task's module, although other tasks have a `train`, a `page` and a `trial` too."""
    others = {n: sys.modules.pop(n) for n in ("train", "build", "page", "trial") if n in sys.modules}
    sys.path[:0] = FOLDERS
    try:
        return importlib.import_module(name)
    finally:
        for folder in FOLDERS:
            sys.path.remove(folder)
        for n in ("train", "build", "page", "trial"):
            sys.modules.pop(n, None)
        sys.modules.update(others)


train, learning_page, page = ours("train"), ours("learning_page"), ours("build").page


def quick(folder, *more):
    script = TASK / "training/train_and_watch.py"
    command = [sys.executable, script, "--quick", "--out", folder, *more]
    return subprocess.run(command, capture_output=True, encoding="utf-8", timeout=300, check=True).stdout


def told(folder):
    return [json.loads(line) for line in (folder / "rounds.jsonl").read_text("utf-8").splitlines()]


def test_the_slopes_are_those_of_the_error():
    dice = np.random.default_rng(0)
    parts = [dice.normal(0, 0.05, shape) for shape in train.world.SHAPES]

    def errors():
        return train.slopes(parts, train.seeds(2), np.random.default_rng(1), 6)

    found = errors()[2]
    for part, slope in zip(parts, found, strict=True):
        steepest = np.unravel_index(np.argmax(np.abs(slope)), slope.shape)
        part[steepest] += 1e-3
        above = errors()[1].mean()
        part[steepest] -= 2e-3
        below = errors()[1].mean()
        part[steepest] += 1e-3
        assert slope[steepest] == pytest.approx((above - below) / 2e-3, rel=0.03)


def test_the_trainer_and_the_field_follow_one_rule():
    """Without chance, both must do the same, up to the rounding of the field."""

    class Always:
        def random(self, shape):
            return np.zeros(shape)

    dice = np.random.default_rng(4)
    parts = [dice.normal(0, 0.1, shape) for shape in train.world.SHAPES]
    rule = train.world.net(np.concatenate([part.ravel() for part in parts]))
    exact = train.world.one_cell()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(train.world, "chance", lambda *_: np.ones((24, 24), bool))
        for step in range(5):
            exact = train.world.grow(exact, rule, 0, step)
    loose, _ = train.forward(parts, train.seeds(1), Always(), 5)
    assert np.abs(exact).max() > train.world.ONE / 2
    assert np.abs(loose[0] - exact / train.world.ONE).max() < 0.02


def test_a_training_goes_on_where_it_stopped(tmp_path):
    quick(tmp_path / "whole", "--rounds", "3")
    quick(tmp_path / "parts", "--rounds", "2")
    assert "Going on after round 2" in quick(tmp_path / "parts", "--rounds", "3")
    whole, parts = told(tmp_path / "whole"), told(tmp_path / "parts")
    assert [line["round"] for line in parts] == [1, 2, 3]
    assert whole[0]["net"] != whole[2]["net"]
    assert json.loads((tmp_path / "whole/net.json").read_text("utf-8")) == whole[2]["net"]
    quick(tmp_path / "parts", "--new", "--seed", "1")
    assert told(tmp_path / "parts")[0]["net"] != told(tmp_path / "parts-1")[0]["net"]


def test_the_command_finds_the_trainer_and_the_page():
    from core.training import trainers

    course = trainers()["grow_a_carrot"]
    assert course.script == TASK / "training/train_and_watch.py"
    assert course.page == TASK / "watch/learning_page.py"


def test_the_page_follows_a_training(tmp_path):
    server = learning_page.LearningServer(tmp_path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    home = f"http://{learning_page.HOST}:{server.server_port}"

    def ask(path, **headers):
        with urllib.request.urlopen(
            urllib.request.Request(home + path, headers=headers), timeout=10
        ) as answer:
            return answer.read()

    try:
        assert json.loads(ask("/rounds")) == []
        quick(tmp_path)
        first, second = json.loads(ask("/rounds"))
        assert len(first["whole"]) == train.world.NUMBERS
        assert json.loads(ask("/rounds?after=1")) == [second]
        assert b"A carrot learns to heal" in ask("/")
        with pytest.raises(urllib.error.HTTPError, match="403"):
            ask("/", Host="evil.example")
    finally:
        server.shutdown()
        server.server_close()


def test_a_file_that_is_no_net_is_refused(tmp_path):
    (tmp_path / "net.json").write_text("[1, 2]", "utf-8")
    with pytest.raises(ValueError, match="not one list of 3136 numbers"):
        learning_page.LearningServer(tmp_path / "net.json", 0)


def test_a_page_needs_nothing_from_outside_and_no_text_breaks_it():
    text = page("</script><b>", "a note", pots=[])
    assert "import " not in text.split('<script type="module">')[1].split("document")[0]
    assert "<script src" not in text
    assert "<link" not in text
    assert "</script><b>" not in text


def test_an_attempt_without_a_net_still_has_a_page(tmp_path):
    page_of = ours("page").page_of

    verdict = {"passed": False, "summary": "net.json is missing"}
    (tmp_path / "rollout.json").write_text(json.dumps({"verdict": verdict}), "utf-8")
    assert "net.json is missing" in page_of(tmp_path, "Somebody")
