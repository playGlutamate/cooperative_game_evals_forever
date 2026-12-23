"""The training that a visitor starts. The tiny form of it is the real thing with small numbers."""

import json
import multiprocessing
import signal
import subprocess
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / "environment")]

import train_live  # noqa: E402
from deeproot.blocks import MILESTONES  # noqa: E402

SMALL = replace(train_live.QUICK, crowd=3, fights=1, checks=1, tests=1)
CLOCK = ("seconds",)


def lines(folder):
    return [json.loads(line) for line in (folder / "rounds.jsonl").read_text().splitlines()]


def without_clock(rows):
    return [{key: value for key, value in row.items() if key not in CLOCK} for row in rows]


@pytest.fixture(scope="module", autouse=True)
def whole_games_after_the_first_round():
    """So that two rounds are enough to see both kinds."""
    before, train_live.FIGHT_ROUNDS = train_live.FIGHT_ROUNDS, 1
    yield
    train_live.FIGHT_ROUNDS = before


@pytest.fixture(scope="module")
def whole(tmp_path_factory, whole_games_after_the_first_round):
    folder = tmp_path_factory.mktemp("whole")
    assert train_live.train(folder, 2, SMALL)
    return folder


def test_the_lines_say_what_training_md_promises(whole):
    start, *middle, test = lines(whole)
    rounds = [row for row in middle if row["kind"] == "round"]
    members = [[r for r in middle if r["kind"] == "member" and r["round"] == n] for n in (0, 1, 2)]
    assert start["kind"] == "start"
    assert start["schema"] == "deeproot-training/1"
    assert start["settings"] == asdict(SMALL)
    assert "fight" in start["learns"]
    assert start["milestones"] == list(MILESTONES)
    assert [(r["round"], r["stage"]) for r in rounds] == [(0, "untrained"), (1, "fight"), (2, "whole game")]
    assert [[m["member"] for m in some] for some in members] == [
        [],
        [*range(SMALL.crowd)],
        [*range(SMALL.crowd)],
    ]
    assert [("reached" in some[0], some[0]["games"]) for some in members[1:]] == [(False, 1), (True, 1)]
    for row, some in zip(rounds[1:], members[1:], strict=True):
        best = some[row["best_member"]]
        assert row["best"] == best["score"] == max(member["score"] for member in some)
        assert (len(row["kept"]), row["kept"][0]) == (SMALL.keep, row["best_member"])
    assert (start["rounds"], start["film_seed"], start["check_seeds"]) == (2, 4242, [2000, 2000])
    assert set(rounds[1]["spread"]) == set(train_live.FIGHT)
    assert set(rounds[2]["spread"]) == set(rounds[2]["numbers"]) == set(train_live.DEFAULTS)
    assert (test["kind"], test["round"], test["games"], test["times_tested"]) == ("test", 2, 1, 1)
    told = (HERE / "TRAINING.md").read_text()
    for row in (start, *middle, test):
        assert not [field for field in row if field != "kind" and f"`{field}`" not in told]


def test_every_round_has_a_real_film_and_the_numbers_are_the_last_ones(whole):
    rounds = [row for row in lines(whole) if row["kind"] == "round"]
    for row in rounds:
        film = json.loads((whole / row["film"]["file"]).read_text())
        assert film["schema"] == "deeproot-film/1"
        assert film["seed"] == row["film"]["seed"] == 4242
    assert json.loads((whole / "numbers.json").read_text()) == rounds[-1]["numbers"]


def test_a_stopped_training_ends_where_an_unbroken_one_does(whole, tmp_path):
    broken = tmp_path / "broken"
    assert train_live.train(broken, 1, SMALL)
    # Stopped between the line of a round and the state that belongs to it.
    with (broken / "rounds.jsonl").open("a") as file:
        file.write('{"kind": "round", "round": 2, "cut o')
    assert train_live.train(broken, 2, train_live.Settings())
    rows = [row for row in without_clock(lines(broken)) if row["kind"] != "test"]
    assert rows == [row for row in without_clock(lines(whole)) if row["kind"] != "test"]
    assert rows[0]["rounds"] == 2
    assert [row["times_tested"] for row in lines(broken) if row["kind"] == "test"] == [1, 2]


def test_a_finished_training_is_not_trained_or_tested_again(whole):
    before = (whole / "rounds.jsonl").read_bytes()
    assert train_live.train(whole, 2, SMALL)
    assert (whole / "rounds.jsonl").read_bytes() == before


@pytest.mark.skipif(sys.platform == "win32", reason="sends the signal of Ctrl+C as Linux and macOS do")
def test_ctrl_c_stops_it_cleanly(tmp_path):
    command = [
        sys.executable,
        str(HERE / "train_live.py"),
        "--out",
        str(tmp_path / "bot"),
        "--quick",
        "--rounds",
        "50",
    ]
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True
    )
    state, end = tmp_path / "bot" / "state.json", time.monotonic() + 90
    while not state.is_file() and time.monotonic() < end:
        time.sleep(0.05)
    train_live.os.killpg(process.pid, signal.SIGINT)
    out, errors = process.communicate(timeout=30)
    assert process.returncode == 0
    assert "Stopped." in out
    assert "Traceback" not in errors
    last = lines(tmp_path / "bot")[-1]
    assert set(last) == {"kind", "further"}
    assert last["kind"] == "stop"
    assert "train deeproot --only fight --rounds " in last["further"]


def test_a_second_ctrl_c_does_not_break_off_the_clean_end(tmp_path, monkeypatch):
    """`core.cli train` sends one more after three seconds, which a slow computer may still need."""

    def stopped(self):
        raise KeyboardInterrupt

    add, before = train_live.Training.add, signal.getsignal(signal.SIGINT)

    def slowly(self, line):
        if line["kind"] == "stop":
            signal.raise_signal(signal.SIGINT)
        add(self, line)

    monkeypatch.setattr(train_live.Trainer, "first_look", stopped)
    monkeypatch.setattr(train_live.Training, "add", slowly)
    try:
        assert not train_live.train(tmp_path / "bot", 1, train_live.QUICK)
    finally:
        signal.signal(signal.SIGINT, before)
    last = lines(tmp_path / "bot")[-1]
    assert set(last) == {"kind", "further"}
    assert last["kind"] == "stop"
    assert "train deeproot --only fight --rounds " in last["further"]


def test_the_end_does_not_wait_for_a_process_that_was_cut_off():
    """Killed while it sent a result, it keeps the turn to send. `Pool.terminate` then never returns."""
    with train_live.helpers() as pool:
        assert pool.apply(abs, (-1,)) == 1
        pool._outqueue._wlock.acquire()
        started = time.monotonic()
        train_live.end(pool, patience=1)
        assert time.monotonic() - started < 20
        assert not multiprocessing.active_children()


def test_a_new_start_keeps_the_earlier_training(tmp_path):
    old = tmp_path / "bot"
    old.mkdir()
    (old / "numbers.json").write_text("{}")
    train_live.set_aside(old)
    assert not old.exists()
    assert (tmp_path / "bot-1" / "numbers.json").read_text() == "{}"


def test_the_share_of_wins_is_given_with_its_uncertainty():
    assert train_live.between(169, 200) == (0.79, 0.89)
    assert train_live.between(0, 8)[0] == 0
    assert train_live.others(range(3000, 3200)) == {"untrained": 50, "by_hand": 111, "shipped": 188}
    assert train_live.others(range(3000, 3008)) == {}


def test_the_command_to_train_further_can_be_typed_as_it_is():
    start, runs = "uv run python -m core.cli train deeproot", train_live.REPOSITORY / "runs"
    assert train_live.command(runs / "deeproot-training", "whole", 30) == f"{start} --rounds 30"
    fight = train_live.command(runs / "deeproot-training-fight", "fight", 18)
    assert fight == f"{start} --only fight --rounds 18"
    other = train_live.command(runs / "my bot", "whole", 40)
    assert other == f"{start} --rounds 40 --out 'runs/my bot'"


def test_no_world_is_used_for_two_things():
    seeds = [
        *train_live.TRAINING_SEEDS,
        *train_live.CURVE_SEEDS,
        *train_live.TEST_SEEDS,
        train_live.FILM_SEED,
    ]
    assert len(set(seeds)) == len(seeds)
