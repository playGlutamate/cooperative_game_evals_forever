import importlib.util
import json
import re
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path

import pytest

FILE = Path(__file__).resolve().parent.parent / "level.py"
spec = importlib.util.spec_from_file_location("perihelion_level_tool", FILE)
tool = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

import perihelion_page  # noqa: E402
import shared_levels  # noqa: E402

LEVELS = shared_levels.shelf()
SLIPKNOT = "pl/playglutamate/slipknot"
HEAD = "title=T\nby=someone\nstart x=150 y=450\n"
PLANET = "planet tide x=560 y=450 size=62\n"
EASY = HEAD + PLANET + "ring x=250 y=450 size=80\nring x=350 y=450 size=80\nwin angle=0 power=50\n"


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty shelf, so that no test depends on the levels that people sent in."""
    monkeypatch.setattr(shared_levels, "HERE", tmp_path)
    monkeypatch.setattr(tool, "HERE", tmp_path)
    home = tmp_path / "so" / "someone"
    home.mkdir(parents=True)
    return home


def put(folder, text, name="mine.txt"):
    file = folder / name
    file.write_text(text, encoding="utf-8")
    return file


@pytest.mark.parametrize("name", LEVELS)
def test_a_person_can_win_every_level_sent_in(name, capsys):
    assert tool.main(["check", str(LEVELS[name])]) == 0, capsys.readouterr().out


def test_no_level_is_where_nobody_sees_it():
    assert shared_levels.strays() == [], "`level.py check` says where they belong"


@pytest.mark.parametrize(
    "place", ["mine.txt", "someone/mine.txt", "so/someone/Mine.TXT", "so/someone/mine", "so/someone/a/b.txt"]
)
def test_a_level_in_the_wrong_place_is_not_passed_over(folder, place, capsys):
    file = folder.parent.parent / place
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(EASY, encoding="utf-8")
    assert tool.main(["check"]) == 1
    said = capsys.readouterr().out
    assert f"FAIL {place}: nobody would see it in this place" in said and "Move it to so/someone/" in said


def test_a_very_easy_level_gets_a_hint(folder, monkeypatch, capsys):
    monkeypatch.setattr(tool, "EASY", 0)
    assert tool.main(["check", str(put(folder, EASY))]) == 0
    assert "may be too easy" in capsys.readouterr().out


def test_check_keeps_the_win_to_itself_unless_asked(folder, capsys):
    file = put(folder, EASY)
    assert tool.main(["check", str(file)]) == 0
    assert "angle=" not in capsys.readouterr().out
    assert tool.main(["check", "--spoil", str(file)]) == 0
    assert "angle=" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (EASY.replace("title=T\n", ""), "add a line `title=...`"),
        (EASY.replace("title=T", f"title={'T' * 31}"), "at most 30"),
        (EASY.replace("by=someone", "by=<b>"), "GitHub name"),
        (EASY.replace("by=someone", "by=another"), "belongs in the folder an/another"),
        (EASY.replace("start x=150 y=450\n", ""), "where the comet waits"),
        (EASY + "start x=1 y=1\n", "line 8: there is already a `start`"),
        (EASY + "comet x=1\n", "line 8: `comet` is unknown"),
        (EASY.replace(PLANET, ""), "1 to 6 planets"),
        (EASY + PLANET * 6, "this has 7"),
        (EASY + "ring x=9 y=9\n" * 7, "at most 8 rings"),
        (HEAD + PLANET, "no ring yet"),
        (EASY.replace("tide", "blue"), "line 4: after `planet` comes how it looks: ember"),
        (EASY.replace("size=62", "size=big"), "size must be a number"),
        (EASY.replace("size=62", "size=nan"), "size must be between 15 and 120"),
        (EASY.replace("size=62", ""), "still needs size="),
        (EASY.replace("size=62", "size=62 size=63"), "size is there twice"),
        (EASY.replace("size=62", "mass=62"), "`mass=62` is not something a planet has"),
        (EASY + "moon rose x=800 y=200 size=20 distance=90 period=0\n", "4 seconds or more"),
        (EASY.replace("x=560", "x=200"), "starts inside the tide planet"),
        (EASY.replace("win angle=0 power=50\n", ""), "win it yourself"),
        (EASY + "first angle=0 power=50\n", "its `first` throw wins already"),
        (EASY.replace("angle=0", "angle=180"), "Did something move since? Win it again"),
        (
            EASY.replace("x=350 y=450 size=80", "x=560 y=450 size=30"),
            "none of them reaches the ring on line 6",
        ),
        (EASY.replace("x=250", "x=240"), "line 5: this ring touches the waiting comet"),
        (EASY.replace("title=T", "title=a\tb"), "no tabs"),
        (EASY.replace("title=T", "title=x" + "\u0301" * 20), "piles of accents"),
        (EASY.replace("x=560", "x=5,6"), "x must be a number, and this is `5,6`"),
        (
            HEAD + PLANET + "ring x=40 y=60\nring x=40 y=860\nring x=1560 y=60 size=30\nring x=1560 y=860\n",
            "none of 10,080 different throws wins it: every ring can be reached",
        ),
    ],
)
def test_problems_are_explained(folder, text, reason, capsys):
    assert tool.main(["check", str(put(folder, text))]) == 1
    assert reason in capsys.readouterr().out


def test_a_win_by_luck_is_not_enough(folder, monkeypatch, capsys):
    monkeypatch.setattr(tool, "ROOM", 442)
    assert tool.main(["check", str(put(folder, EASY))]) == 1
    assert "luck, not a steady thumb" in capsys.readouterr().out


def test_a_file_name_that_a_link_could_not_hold(folder, capsys):
    assert tool.main(["check", str(put(folder, EASY, "My Level.txt"))]) == 1
    assert "small letters" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["check", "play", "rings"])
def test_a_wrong_path_is_explained(command, folder, capsys):
    assert tool.main([command, str(folder / "nope.txt")]) == 1
    assert "there is no file at" in capsys.readouterr().out


def test_order_and_notes_do_not_matter():
    lines = EASY.splitlines()
    mixed = "; note\n# note\n" + "\n\n".join(reversed(lines)).replace("x=150 y=450", "y = 450, x= 150,")
    a, b = shared_levels.read_level(EASY), shared_levels.read_level(mixed)
    assert (a.level.start, a.level.bodies, a.win) == (b.level.start, b.level.bodies, b.win)


def test_the_guide_leads_to_a_level(folder, capsys):
    """The file of step 1, with the first rings that step 2 prints, passes step 5."""
    guide = (FILE.parent / "README.md").read_text(encoding="utf-8")
    block = guide[guide.index("   title=") :].split("   ```")[0].replace("yourname", "someone")
    text = "\n".join(line.strip() for line in block.splitlines()) + "\n"
    file = put(folder, text)
    assert tool.main(["rings", str(file)]) == 0
    sets = re.split(r"; \d\n", capsys.readouterr().out)[1:]
    assert 1 <= len(sets) <= 3
    for rings in sets:
        put(folder, text + rings)
        assert tool.main(["check", str(file)]) == 0, capsys.readouterr().out


def test_rings_along_a_throw_of_your_own(folder, capsys):
    slipknot = shared_levels.open_level(LEVELS[SLIPKNOT])
    level = replace(slipknot.level, rings=())
    assert (course := tool.lay(level, slipknot.win)) and course.win == slipknot.win
    file = put(folder, HEAD + PLANET)
    assert tool.main(["rings", str(file), "--throw", "0", "50"]) == 1
    assert "no good places along that throw" in capsys.readouterr().out


@pytest.fixture
def ask():
    with perihelion_page.PageServer(port=0) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(path, body=None):
            data = None if body is None else json.dumps(body).encode()
            url = f"http://127.0.0.1:{server.server_port}{path}"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data), timeout=20) as answer:
                    return answer.status, json.loads(answer.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        yield request
        server.shutdown()


def test_the_page_shows_and_plays_levels(folder, ask):
    put(folder, EASY)
    put(folder, "title=Oops\n", "oops.txt")
    put(folder.parent.parent, EASY, "lost.txt")
    good, bad, lost = ask("/api/levels")[1]["levels"]
    assert (good["id"], good["by"], good["proven"]) == ("so/someone/mine", "someone", True)
    assert "win" not in json.dumps(good), "the page must not know the answer"
    assert bad["file"] == "oops.txt" and "by=" in bad["error"]
    assert lost["file"] == "lost.txt" and "Move it to so/someone/lost.txt" in lost["error"]
    assert good["first"] == {"angle": 0, "power": 50}
    put(folder, EASY + "first angle=180 power=90\n")
    assert ask("/api/levels")[1]["levels"][0]["first"] == {"angle": 180, "power": 90}
    status, flight = ask("/api/levels", {"id": good["id"], "angle": 0, "power": 50})
    assert status == 200 and flight["end"] == "cleared"


def test_hints_need_a_win_that_wins(folder, ask):
    aim = {"id": "so/someone/mine", "angle": 90, "power": 50}
    put(folder, EASY)
    assert ask("/api/hint", aim)[1]["hint"] == "Hint: turn your aim clockwise."
    for draft in (EASY.replace("angle=0", "angle=180"), EASY.replace("win angle=0 power=50\n", "")):
        put(folder, draft)
        assert ask("/api/hint", aim) == (200, {"hint": ""})


@pytest.mark.parametrize("name", ["so/someone/other", "../../page/days", "", None, 5, ["so"]])
def test_only_levels_on_the_shelf_can_be_played(folder, ask, name):
    put(folder, EASY)
    status, answer = ask("/api/levels", {"id": name, "angle": 0, "power": 50})
    assert (status, answer["error"]) == (400, "there is no such level")


def test_play_prints_the_address_of_the_level(folder, monkeypatch, capsys):
    monkeypatch.setattr(perihelion_page.PageServer, "serve_forever", lambda server: None)
    assert tool.main(["play", str(put(folder, EASY)), "--port", "0"]) == 0
    assert "/#level=so/someone/mine " in capsys.readouterr().out
