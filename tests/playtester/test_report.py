"""The report: what it counts, what it quotes, and that nobody's words can break it."""

import contextlib
import json
import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from playtester.agents.record import Recorder
from playtester.agents.run import Plan, play
from playtester.commands.report import add_command
from playtester.examples.lantern import Lantern
from playtester.games import open_game
from playtester.report import compare
from playtester.report.build import Report, same_topic
from playtester.report.markdown import safe
from playtester.report.schema import REPORT
from playtester.report.write import write_report

NASTY = '</script><img src=x onerror=alert(1)> @everyone ![x](http://evil.example/a.png) `| # "'


class Tape:
    """Writes the record of a run by hand, as `playtester run` would have."""

    def __init__(self, folder: Path, name: str = "run", seed: int = 1) -> None:
        self.folder = folder / name
        (self.folder / "frames").mkdir(parents=True)
        self.out = Recorder(self.folder)
        game = {"name": "Tape", "version": "1", "engine": "", "about": ""}
        self.out.write(
            "run",
            run=name,
            began="2026-12-24T00:00:00Z",
            seed=seed,
            question="",
            game=game,
            limits={},
            feelings=["enjoyment", "confusion"],
        )

    def player(self, name: str, kind: str = "model", agent: str = "m") -> None:
        self.out.write("player", name, persona="first-timer", title="T", agent=agent, kind=kind)
        self.step(name, 0, "start", "a room")

    def step(self, name: str, number: int, action: str, text: str, **more) -> None:
        line = {
            "ok": True, "error": "", "status": "playing", "events": [], "problems": [], "state": None,
            "frame": None, "arguments": {}, **more,
        }  # fmt: skip
        self.out.write("step", name, step=number, action=action, text=text, place=text, **line)

    def feel(self, name: str, step: int, enjoyment: float, confusion: float, note: str = "") -> None:
        values = {"enjoyment": enjoyment, "confusion": confusion}
        self.out.write("feel", name, step=step, time=step * 2.0, why="asked", values=values, note=note)

    def note(self, name: str, step: int, kind: str, about: str, text: str) -> None:
        self.out.write("note", name, step=step, kind=kind, about=about, text=text)

    def end(self, name: str, actions: int, **review) -> None:
        if review:
            self.out.write("review", name, step=actions, **review)
        self.out.write(
            "end", name, reason="finished", actions=actions, status="playing", spent={"cost": 0.01}
        )

    def report(self) -> Report:
        self.out.write("done", interrupted=False)
        return write_report(self.folder)


def found(report: Report) -> list[tuple[str, str, int]]:
    return [(f["kind"], f["basis"], len(f["players"])) for f in report.findings]


def test_players_agree_only_if_they_speak_of_the_same_thing(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    for name in ("1-a", "2-b", "3-c"):
        tape.player(name)
    tape.note("1-a", 0, "confusing", "the locked door", "It does not say what opens it.")
    tape.note("2-b", 0, "stuck", "locked doors", "No idea how to open them.")
    tape.note("3-c", 0, "fun", "the locked door", "A nice riddle.")
    report = tape.report()
    assert found(report) == [("confusing", "said", 2), ("fun", "said", 1)]
    assert "2 of 3 players" in (report.path / "report.md").read_text(encoding="utf-8")


def test_feelings_are_kept_one_by_one_and_never_made_up(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    for name, kind in (("1-a", "model"), ("2-b", "model"), ("3-c", "random")):
        tape.player(name, kind)
    tape.feel("1-a", 0, 0.5, 0.0, "New.")
    tape.feel("1-a", 5, 0.9, 0.2, "The jump clicked.")
    tape.feel("1-a", 10, 0.1, 0.8, "Lost.")
    tape.out.write("feel_missed", "1-a", step=15, why="asked")
    tape.feel("2-b", 0, 0.2, 0.0)
    report = tape.report()
    assert report.feelings[1] == {
        "player": "1-a", "action": 5, "time": 10.0, "enjoyment": 0.9, "confusion": 0.2,
        "note": "The jump clicked.",
    }  # fmt: skip
    assert [p["felt"].get("enjoyment") for p in report.data["players"]] == [0.5, 0.2, None]
    assert report.enjoyment == 0.35 and report.data["players"][0]["feelings_missed"] == 1
    text = (report.path / "report.md").read_text(encoding="utf-8")
    assert "| 1-a | enjoyment | ▅▇▂ | 0.50 |" in text
    assert "Best moment of 1-a: enjoyment 0.9 at action 5: The jump clicked." in text
    assert "3-c | enjoyment" not in text


def test_without_a_model_there_are_no_feelings(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a", "random")
    report = tape.report()
    assert report.feelings == [] and report.enjoyment is None and report.confusion is None


def test_words_decide_what_is_the_same() -> None:
    def note(about: str, text: str = "") -> dict:
        return {"about": about, "text": text}

    assert same_topic(note("jumping"), note("the jump"))
    assert not same_topic(note("the red door"), note("the music"))
    assert not same_topic(note("the game"), note("this game"))


def test_going_in_circles_is_measured_for_models_only(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    for name, kind in (("1-a", "model"), ("2-b", "random")):
        tape.player(name, kind)
        for number in range(1, 15):
            tape.step(name, number, "go", "a room" if number % 2 else "a hall")
    report = tape.report()
    stuck = [f for f in report.findings if f["kind"] == "stuck"]
    assert [f["players"] for f in stuck] == [["1-a"]]
    assert "From action 3 to 14" in stuck[0]["detail"]


def test_an_action_that_never_does_anything_is_found(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a", "random")
    for number in range(1, 8, 2):
        tape.step("1-a", number, "sing", "a room" if number == 1 else f"hall {number - 1}")
        tape.step("1-a", number + 1, "go", f"hall {number + 1}")
    report = tape.report()
    assert [f["title"] for f in report.findings] == ["`sing` never did anything"]


def test_errors_of_the_engine_are_counted_once_each(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a", "random")
    tape.step("1-a", 1, "go", "x", problems=["player.gd:41 bad index 3"])
    tape.step("1-a", 2, "go", "y", problems=["player.gd:41 bad index 9"])
    report = tape.report()
    assert found(report) == [("problem", "measured", 1)]
    assert report.findings[0]["times"] == 2 and "1 error" in report.headline


def test_an_error_in_python_is_named_by_its_last_line(tmp_path: Path) -> None:
    class Leaky(Lantern):
        def act(self, name: str, arguments: dict) -> None:
            raise KeyError("plank 3 is not there")

    report = play(
        Plan("random", max_actions=2, seed=1, root=tmp_path), lambda: open_game(Leaky), say=lambda _: None
    )
    assert len(report.errors) == 1
    assert re.fullmatch(r"KeyError: 'plank 3 is not there' \(test_report\.py, line \d+\)", report.errors[0])


def test_a_claimed_win_is_not_a_win(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a")
    tape.end("1-a", 3, ending="won", summary="I won!")
    report = tape.report()
    assert report.status == "playing"
    assert "neither a win nor a loss" in report.headline and "The player says that it won." in report.headline
    assert "the game did not say so" in (report.path / "report.md").read_text(encoding="utf-8")


def test_a_game_that_tells_no_result_is_not_called_lost(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    for name in ("red", "blue"):
        tape.player(name)
        tape.end(name, 9, ending="won", summary="We did it.")
    headline = tape.report().headline
    assert headline.endswith("neither a win nor a loss in 18 actions. Both players say that they won.")

    lost = Tape(tmp_path, "lost")
    for name in ("red", "blue"):
        lost.player(name)
        lost.step(name, 4, "go", "dark", status="lost")
        lost.end(name, 4, ending="lost", summary="Dark.")
    assert "0 of 2 players won" in lost.report().headline and "say" not in lost.report().headline


def test_a_record_that_breaks_off_can_be_read(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a")
    with (tape.folder / "transcript.jsonl").open("a", encoding="utf-8") as file:
        file.write('{"type": "step", "player": "1-')
    report = write_report(tape.folder)
    assert not report.data["complete"]
    assert "stopped before its end" in (tape.folder / "report.md").read_text(encoding="utf-8")


def test_words_of_games_and_models_stay_words(tmp_path: Path) -> None:
    tape = Tape(tmp_path)
    tape.player("1-a")
    tape.step("1-a", 1, "go", NASTY, problems=[NASTY], events=[NASTY])
    tape.note("1-a", 1, "bug", NASTY, NASTY)
    tape.end("1-a", 1, ending="gave_up", summary=NASTY, fun=NASTY, confusing=NASTY)
    report = tape.report()
    page = (report.path / "report.html").read_text(encoding="utf-8")
    assert page.count("</script>") == 1 and "<img src=x" not in page
    text = (report.path / "report.md").read_text(encoding="utf-8")
    assert "@everyone" not in text and "http://" not in text and not re.search(r"(?<!\\)<(img|/script)", text)
    assert "\\<img" in safe(NASTY) and safe("You win!") == "You win!"


@contextlib.contextmanager
def open_browser() -> Iterator[Any]:
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        ours = [
            None,
            *filter(None, map(shutil.which, ("chromium", "google-chrome", "/opt/pw-browsers/chromium"))),
        ]
        for program in ours:
            try:
                browser = p.chromium.launch(executable_path=program)
                break
            except api.Error:
                continue
        else:
            pytest.skip("no browser here")
        yield browser
        browser.close()


def test_the_page_works_in_a_browser(tmp_path: Path) -> None:
    plan = Plan("random", max_actions=60, seed=3, root=tmp_path)
    report = play(plan, lambda: open_game(Lantern), say=lambda _: None)
    with open_browser() as browser:
        page = browser.new_page(viewport={"width": 390, "height": 800})
        problems: list[str] = []
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto((report.path / "report.html").as_uri())
        assert report.headline in page.inner_text("main")
        page.click("#on")
        page.keyboard.press("ArrowRight")
        assert page.inner_text("#now").startswith("2.")
        assert page.eval_on_selector("#stage img", "image => image.naturalWidth") == 336
        assert page.evaluate("document.documentElement.scrollWidth") == 390
    assert problems == []


def test_report_json_has_the_shape_that_we_promise(tmp_path: Path) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    tape = Tape(tmp_path)
    tape.player("1-a")
    crash = {"action": "go", "arguments": {}, "message": "gone", "log": "", "exit_code": 1, "steps": []}
    tape.out.write("crash", "1-a", step=1, **crash)
    tape.note("1-a", 1, "idea", "a map", "Would help.")
    tape.feel("1-a", 1, 0.5, 0.5)
    tape.end("1-a", 1, ending="gave_up", summary="s", fun="f", confusing="c", play_again=2)
    tape.report()
    made = json.loads((tape.folder / "report.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(REPORT)
    jsonschema.validate(made, REPORT)
    # What the schema does not know could change without anybody noticing.
    # `taste` and `improvements` are there once the run was judged.
    assert set(made) == set(REPORT["required"]) == set(REPORT["properties"]) - {"taste", "improvements"}
    assert set(made["players"][0]) == set(REPORT["properties"]["players"]["items"]["properties"])


def test_before_and_after(tmp_path: Path) -> None:
    def run(name: str, *, fixed: bool) -> dict:
        tape = Tape(tmp_path, name, seed=1 if fixed else 2)
        tape.player("1-a")
        if not fixed:
            again = {
                "tries": 2,
                "happened": 2,
                "shortened": False,
                "file": "bugs/1.txt",
                "seed": 2,
                "steps": [],
            }
            crash = {
                "action": "go",
                "arguments": {},
                "message": "gone",
                "log": "",
                "exit_code": 1,
                "steps": [],
            }
            tape.out.write("crash", "1-a", step=1, **crash)
            tape.out.write("confirmed", "1-a", step=1, kind="crash", **again)
        tape.note("1-a", 1, "confusing", "the locked door", "What opens it?")
        if fixed:
            tape.note("1-a", 1, "fun", "the music", "Nice.")
            tape.step("1-a", 7, "go", "out", status="won")
        tape.end(
            "1-a", 9, ending="won" if fixed else "gave_up", summary="s", fun="f", confusing="c", play_again=4
        )
        return tape.report().data

    result = compare.compare(run("old", fixed=False), run("new", fixed=True))
    assert [f["kind"] for f in result["gone"]] == ["crash"]
    assert [f["kind"] for f in result["new"]] == ["fun"]
    assert [s["after"]["kind"] for s in result["still"]] == ["confusing"]
    text = compare.markdown(result)
    assert "| Actions until the win (median) | – | 7 |" in text
    assert "chance" in text and "seeds were different" in text
    assert "--agent script:.playtester/runs/old/bugs/1.txt --seed 2" in text


def test_a_report_begins_with_what_changed_since_the_last_run(tmp_path: Path) -> None:
    def run(name: str, enjoyment: float, agent: str = "m") -> Report:
        tape = Tape(tmp_path / "runs", name)
        tape.player("1-a", agent=agent)
        tape.feel("1-a", 0, enjoyment, 0.5)
        if enjoyment < 0.5:
            tape.note("1-a", 1, "confusing", "the locked door", "What opens it?")
        tape.end("1-a", 9, ending="saw_enough", summary="s", fun="f", confusing="c")
        return tape.report()

    assert run("1", 0.2).data["since_last"] is None
    assert run("2", 0.4, agent="somebody else").data["since_last"] is None
    third = run("3", 0.8)
    assert third.data["since_last"]["run"] == "1"
    text = (third.path / "report.md").read_text(encoding="utf-8")
    assert (
        "Enjoyment, 0 to 1 (mean): 0.2 → 0.8" in text
        and "Not seen again: The locked door (confusing)" in text
    )
    assert text.index("Since the last run") < text.index("How it felt")


def test_the_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import argparse

    parser = argparse.ArgumentParser()
    add_command(parser.add_subparsers())

    def report(*words: str) -> str:
        args = parser.parse_args(["report", *words])
        assert args.run(args) == 0
        return capsys.readouterr().out

    (tmp_path / "playtester.toml").write_text('[game]\npython = "a:b"\n', encoding="utf-8")
    (tmp_path / "deep").mkdir()
    monkeypatch.chdir(tmp_path / "deep")
    first = play(
        Plan("random", max_actions=5, seed=1, root=tmp_path), lambda: open_game(Lantern), say=lambda _: None
    )
    assert "report.html" in report("--no-open")
    assert json.loads(report("--json"))["run"] == first.path.name
    assert report("--markdown").startswith("## Playtest of Lantern")
    assert "Before and after" in report(first.path.name, first.path.name)
    assert json.loads(report("--schema"))["title"] == "Report of a playtest"
