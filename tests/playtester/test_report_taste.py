"""The report of a run that was judged. The session, the feelings and the advice in here are TEST DATA:
no model played, and nobody felt any of it."""

import contextlib
import json
from pathlib import Path

import pytest

from playtester.adapters.python.playtester_adapter import Refused
from playtester.agents.scripted import lines_of
from playtester.errors import PlaytesterError
from playtester.examples.lantern import STEPS, Lantern
from playtester.report.schema import REPORT
from playtester.report.write import write_report
from playtester.taste.contract import IMPROVEMENTS_SCHEMA, TASTE_SCHEMA
from tests.playtester.test_report import NASTY, Tape

SAID = (
    # action, emotion, strength, quote, cause
    (1, "curiosity", 0.5, "TEST DATA: What is behind that door?", "A door that is drawn unlike the others."),
    (4, "confusion", 0.7, "TEST DATA: I pressed it and nothing happened.", "The lever gives no answer."),
    (
        9,
        "frustration",
        0.9,
        "TEST DATA: Three times now, and no word why.",
        "Still no answer.",
    ),
    (15, "joy", 0.8, "TEST DATA: Oh, the whole hall lights up!", "The lamps come on one after the other."),
    (18, "boredom", 0.3, "TEST DATA: Another walk back.", "The way back is long and empty."),
)


def judged(folder: Path, improved: bool = True) -> Tape:
    tape = Tape(folder)
    tape.player("1-a")
    game = Lantern()
    game.reset(1)
    for number in range(1, 21):
        frame = tape.out.frame(game.screenshot(), "image/png") if number % 2 else None
        with contextlib.suppress(Refused):
            game.act("move", {"direction": list(STEPS)[number // 5 % 4]})
        tape.step("1-a", number, "go", f"room {number}", frame=frame)
        if number == 9:
            tape.out.write("thinking", "1-a", step=9, text="TEST DATA: Perhaps from the left.")
            tape.out.write("reflection", "1-a", step=9, text="TEST DATA: The lever is a riddle to me.")
    tape.end("1-a", 20, ending="saw_enough", summary="TEST DATA")
    moments = [
        {"player": "1-a", "action": a, "emotion": e, "strength": s, "quote": q, "cause": c, "frame": ""}
        for a, e, s, q, c in SAID
    ]
    taste = {
        "schema": TASTE_SCHEMA, "run": "run", "game": "Tape", "player_model": "m",
        "judge_model": "test-judge",
        "summary": "TEST DATA: a riddle that hides its answers, and one great moment of light.",
        "moments": moments, "dropped": 1,
        "verdicts": [
            {"criterion": "feedback", "score": 0.2, "why": "The lever never answers.", "moments": [1, 2]},
            {"criterion": "delight", "score": 0.8, "why": "The lamps.", "moments": [3, 99]},
            {"criterion": "replay", "score": None, "why": "It never said.", "moments": []},
        ],
    }  # fmt: skip
    (tape.folder / "taste.json").write_text(json.dumps(taste), encoding="utf-8")
    advice = {
        "title": "Let the lever answer", "problem": "It is silent when the door is barred.",
        "change": "Play a dull knock and shake the lever for 200 ms.", "files": ["lever.py"],
        "moments": [1, 2], "helps": ["people", "agents"], "effort": "small",
        "check": "Nobody pulls it more than twice.",
        "evidence": [
            {"run": "another", "moment": 0, "player": "1-a", "action": 3, "emotion": "joy", "quote": "Hm?"}
        ],
    }  # fmt: skip
    whole = {"schema": IMPROVEMENTS_SCHEMA, "run": "run", "improvements": [advice]}
    if improved:
        (tape.folder / "improvements.json").write_text(json.dumps(whole), encoding="utf-8")
    tape.out.write("done", interrupted=False)
    return tape


def test_a_run_that_nobody_judged_has_the_report_that_it_always_had(tmp_path: Path) -> None:
    tape = judged(tmp_path)
    for name in ("taste.json", "improvements.json"):
        (tape.folder / name).unlink()
    data = write_report(tape.folder).data
    assert "taste" not in data and "improvements" not in data
    assert "Was it fun" not in (tape.folder / "report.md").read_text(encoding="utf-8")


def test_moments_get_a_picture_of_their_run_and_places_that_exist(tmp_path: Path) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    tape = judged(tmp_path)
    data = write_report(tape.folder).data
    jsonschema.validate(json.loads((tape.folder / "report.json").read_text(encoding="utf-8")), REPORT)
    frames = {line["step"]: line["frame"] for line in lines_of(tape.folder) if line["type"] == "step"}
    # Action 4 had no picture of its own: the player still saw the one of action 3.
    assert [m["frame"] for m in data["taste"]["moments"][:2]] == [frames[1], frames[3]]
    assert [v["moments"] for v in data["taste"]["verdicts"]] == [[1, 2], [3], []]


def test_a_picture_from_elsewhere_is_not_taken(tmp_path: Path) -> None:
    tape = judged(tmp_path)
    path = tape.folder / "taste.json"
    taste = json.loads(path.read_text(encoding="utf-8"))
    taste["moments"][0]["frame"] = "../../secret.png"
    path.write_text(json.dumps(taste), encoding="utf-8")
    assert write_report(tape.folder).data["taste"]["moments"][0]["frame"].startswith("frames/")


def test_the_short_form_says_all_in_words(tmp_path: Path) -> None:
    text = (write_report(judged(tmp_path).folder).path / "report.md").read_text(encoding="utf-8")
    assert "is not a measure of fun" in text
    assert "**frustration** (action 9, strength 0.9): “TEST DATA: Three times now, and no word why.”" in text
    assert "| Answers to actions | 0.2 | The lever never answers. | 4, 9 |" in text
    assert "| not shown |" in text
    assert "1. **Let the lever answer** (small, helps people and agents)." in text and "In lever.py" in text
    assert "1 moment left out" in text


def test_words_in_a_verdict_stay_words(tmp_path: Path) -> None:
    tape = judged(tmp_path)
    path = tape.folder / "taste.json"
    taste = json.loads(path.read_text(encoding="utf-8"))
    taste["summary"] = taste["moments"][0]["quote"] = taste["verdicts"][0]["why"] = NASTY
    path.write_text(json.dumps(taste), encoding="utf-8")
    write_report(tape.folder)
    page = (tape.folder / "report.html").read_text(encoding="utf-8")
    assert page.count("</script>") == 1 and "<img src=x" not in page
    assert "@everyone" not in (tape.folder / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("broken", ["{", "[]", '{"schema": "playtester-taste/1", "moments": []}'])
def test_a_broken_file_is_named(tmp_path: Path, broken: str) -> None:
    tape = judged(tmp_path)
    (tape.folder / "taste.json").write_text(broken, encoding="utf-8")
    with pytest.raises(PlaytesterError, match=r"taste\.json"):
        write_report(tape.folder)


@pytest.mark.parametrize("width", [390, 1280])
def test_the_page_leads_from_a_dot_to_its_moment(tmp_path: Path, width: int) -> None:
    from tests.playtester.test_report import open_browser

    tape = judged(tmp_path)
    write_report(tape.folder)
    with open_browser() as browser:
        page = browser.new_page(viewport={"width": width, "height": 800})
        problems: list[str] = []
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.goto((tape.folder / "report.html").as_uri())
        page.wait_for_selector(".lanes circle")
        assert page.locator(".lanes circle").count() == len(SAID)
        page.locator(".lanes circle").nth(2).click()
        assert "Three times now" in page.inner_text(".chosen")
        page.click(".chosen .thumb")
        assert page.inner_text("#now").startswith("9.")
        assert "The lever is a riddle to me." in page.inner_text("#moment")
        page.click("#on")
        assert "Perhaps from the left." in page.inner_text("#moment")
        assert page.evaluate("document.documentElement.scrollWidth") == width
        assert problems == []
