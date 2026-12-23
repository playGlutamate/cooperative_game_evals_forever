"""Boards that people can enter: a made-up one for the rules, and the real ones for their files."""

from __future__ import annotations

import re
import subprocess
import sys

import pytest

from core import records, tasks
from core.errors import UsageError
from core.tasks import REPO

MEASURE = """
import json, sys
text = open(sys.argv[1]).read().split()
if text[0] == "bad":
    sys.exit("cannot measure this: it is bad")
print(json.dumps({"size": float(text[0]), **({"problem": "it is " + text[1]} if len(text) > 1 else {})}))
"""


@pytest.fixture
def board(tmp_path, monkeypatch):
    root = tmp_path / "playtest_environments"
    folder = root / "ne" / "newcomer" / "pebbles" / "derived_tasks" / "big_pebble"
    (folder / "records").mkdir(parents=True)
    (folder / "records" / "0050_somebody.txt").write_text("50\n")
    (folder / "measure.py").write_text(MEASURE)
    (folder / "record.toml").write_text(
        'schema = "cge-record/1"\ntitle = "The biggest pebble"\ngoal = "Its weight."\n'
        'make = "a pebble"\nunit = "grams"\nbetter = "more"\nmark = 10.0\n'
        'digits = "04.0f"\nsuffix = ".txt"\nmeasure = "measure.py"\nkey = "size"\nstart = "3\\n"\n'
        'programs = ["digger"]\n'
    )
    monkeypatch.setattr(tasks, "ENVIRONMENTS", root)
    monkeypatch.chdir(tmp_path)
    return records.find("big_pebble")


def run(*arguments):
    import argparse

    parser = argparse.ArgumentParser()
    records.add_commands(parser.add_subparsers())
    args = parser.parse_args(["record", *arguments])
    return args.run(args)


def test_the_way_from_nothing_to_the_board(board, tmp_path, capsys):
    assert run()
    assert "To beat: 50 grams, by somebody." in capsys.readouterr().out
    assert run("big_pebble")
    assert "To enter: at least 10 grams." in capsys.readouterr().out
    draft = tmp_path / "big_pebble.local.txt"
    assert draft.read_text() == "3\n"
    assert run("big_pebble", str(draft))
    assert "It cannot enter yet: it takes at least 10 grams." in capsys.readouterr().out
    draft.write_text("61\n")
    assert run("big_pebble")
    assert draft.read_text() == "61\n", "a try is never overwritten"
    assert run("big_pebble", str(draft))
    assert "That is a new record!" in capsys.readouterr().out
    assert len(board.entries()) == 1, "measuring changes nothing"
    assert run("big_pebble", str(draft), "--enter", "new-comer")
    said = capsys.readouterr().out
    assert "big_pebble/records?filename=0061_new-comer.txt" in said
    assert [(e.value, e.author) for e in board.entries()] == [(61, "new-comer"), (50, "somebody")]


def test_an_entry_need_not_be_the_best(board, tmp_path, capsys):
    (tmp_path / "mine").write_text("20")
    assert run("big_pebble", "mine", "--enter", "me")
    assert "good for place 2" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "name", "why"),
    [
        ("9", "me", "at least 10 grams"),
        ("99 wet", "me", "it is wet"),
        ("bad", "me", "it is bad"),
        ("50\n", "me", "a tie does not enter"),
        ("50 ", "a-copy", "a tie does not enter"),
        ("50.2", "somebody", "a tie does not enter"),
        ("99", "../me", "not a GitHub name"),
        ("99", "", "not a GitHub name"),
    ],
)
def test_what_cannot_enter(board, tmp_path, text, name, why):
    (tmp_path / "mine").write_text(text)
    with pytest.raises(UsageError, match=re.escape(why)):
        run("big_pebble", "mine", "--enter", name)
    assert len(board.entries()) == 1


def test_a_file_with_a_wrong_name_stops_nothing(board, capsys):
    for name in ("notes.txt", "x_me.txt", "0099_me.json", "0099_a_b.txt", "0099_.txt"):
        (board.folder / "records" / name).write_text("99")
    assert run()
    assert "To beat: 50 grams" in capsys.readouterr().out


def test_a_new_board_has_no_leader(board, tmp_path, capsys):
    (board.folder / "records" / "0050_somebody.txt").unlink()
    assert run()
    assert "nobody has entered yet" in capsys.readouterr().out
    (tmp_path / "mine").write_text("11")
    assert run("big_pebble", "mine")
    assert "a new record" in capsys.readouterr().out


def test_a_program_of_ours_is_not_named_as_a_person(board, capsys):
    (board.folder / "records" / "0070_digger.txt").write_text("70")
    assert run()
    assert "To beat: 70 grams, by a search program of ours." in capsys.readouterr().out


def test_unknown_boards_and_missing_files_are_explained(board):
    with pytest.raises(UsageError, match="Did you mean big_pebble"):
        run("big_peble")
    with pytest.raises(UsageError, match="there is no file"):
        run("big_pebble", "nowhere.txt")
    with pytest.raises(UsageError, match="which file"):
        run("big_pebble", "--enter", "me")


@pytest.mark.parametrize("name", list(records.boards()))
def test_every_real_entry_is_named_as_the_command_names_it(name):
    board = records.find(name)
    assert board.entries()
    assert (board.folder / board.measure).is_file()
    assert not board.look or (board.folder / board.look).is_file()
    assert {entry.file for entry in board.entries()} == set((board.folder / "records").iterdir()), (
        "a wrong name"
    )
    assert len({entry.value for entry in board.entries()}) == len(board.entries()), "a tie does not enter"
    for entry in board.entries():
        assert entry.file.name == f"{board.written(entry.value)}_{entry.author}{board.suffix}"
        assert records.NAME.fullmatch(entry.author)
        assert board.passes(entry.value)


def test_a_first_try_can_be_measured(tmp_path):
    board = records.find("draw_a_heart")
    draft = tmp_path / board.draft
    draft.write_text(board.start)
    value, problem = records.measure(board, draft)
    assert value > board.mark
    assert "apart" in problem


def test_the_page_names_every_board_and_only_real_commands():
    page = (REPO / "docs" / "records.md").read_text(encoding="utf-8")
    assert set(re.findall(r"^\| \[`(\w+)`\]", page, re.MULTILINE)) == set(records.boards())
    for used in re.findall(r"core\.cli record (\w+)", page):
        assert used in records.boards()
    done = subprocess.run(
        [sys.executable, "-m", "core.cli", "record"], cwd=REPO, capture_output=True, text=True
    )
    assert done.returncode == 0
    assert "docs/records.md" in done.stdout
