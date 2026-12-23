"""The pages of attempts that gave an answer. The answers are made up here, in a temporary folder."""

import json
import runpy
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1]
TASKS = WEB.parents[1] / "derived_tasks"
NASTY = "</script><b>"


def told(page):
    return json.loads(page.split('id="told">', 1)[1].split("</script>", 1)[0])


def record(folder, task, metrics=None):
    verdict = {"passed": False, "summary": NASTY, "checks": [], "metrics": metrics or {}}
    data = {"task": f"playglutamate/deeproot/{task}", "model": "nobody", "verdict": verdict}
    (folder / "rollout.json").write_text(json.dumps(data), encoding="utf-8")


def page_of(task, folder):
    page = runpy.run_path(str(TASKS / task / "watch" / "page.py"))["page_of"](folder, NASTY)
    assert NASTY not in page and "<!--" not in page.split("</head>")[0]
    assert "Content-Security-Policy" in page
    return told(page)


def grade(task, folder, answer):
    """Through the task's own grader, which writes what the page reads."""
    (folder / "submission").mkdir()
    (folder / "submission" / "answer.json").write_text(json.dumps(answer), encoding="utf-8")
    runpy.run_path(str(TASKS / task / "task" / "verifier" / "grade.py"))["main"](
        folder / "submission", folder
    )


def test_where_was_this_shows_what_the_grader_read(tmp_path):
    answer = {
        "photo_01": {"x": 10, "z": 52, "facing": 135, "why": NASTY},
        "photo_02": {"x": "10"},
        NASTY: {"x": 1, "z": 1, "facing": 1},
    }
    grade("where_was_this", tmp_path, answer)
    record(tmp_path, "where_was_this")
    data = page_of("where_was_this", tmp_path)
    assert [photo["given"] for photo in data["photos"]] == [{"x": 10, "z": 52, "facing": 135}] + [None] * 11
    truth = json.loads((TASKS / "where_was_this/task/verifier/truth.json").read_text("utf-8"))
    assert [photo["true"] for photo in data["photos"]] == list(truth.values())
    assert len(data["ground"]) == 64 * 64 and all(0 < height < 48 for height in data["ground"])


def test_what_went_wrong_shows_what_the_grader_read(tmp_path):
    answer = {"run_1": {"order": "gfedcba", "ended_by": "Fall"}, "run_2": {"order": "\ud800", "ended_by": 7}}
    grade("what_went_wrong", tmp_path, answer)
    record(tmp_path, "what_went_wrong")
    runs = page_of("what_went_wrong", tmp_path)["runs"]
    assert runs[0]["given"] == {"order": "GFEDCBA", "ended_by": "fall"}
    assert runs[1]["given"]["ended_by"] == "7" and runs[2]["given"] is None
    assert all(sorted(run["pictures"]) == list("ABCDEFG") for run in runs)


@pytest.mark.parametrize("task", ["where_was_this", "what_went_wrong", "draw_the_world"])
def test_an_attempt_without_an_answer_has_a_page_too(task, tmp_path):
    record(tmp_path, task)
    data = page_of(task, tmp_path)
    items = next(data[name] for name in ("photos", "runs", "pictures") if name in data)
    assert items and all(item["given"] is None for item in items)


def well_turns(folder, calls):
    for keeper, mine in enumerate(calls):
        entries = [
            {"role": "tool", "tool": tool, "arguments": arguments, "content": [], "is_error": error}
            for tool, arguments, error in mine
        ]
        text = "".join(json.dumps(entry) + "\n" for entry in entries)
        (folder / f"transcript_player_{keeper + 1}.jsonl").write_text(text, encoding="utf-8")


def test_twelve_wells_follows_the_four_transcripts(tmp_path):
    say = ("say", {"message": NASTY}, False)
    calls = [
        [("dig", {"field": 99, "column": 1, "row": 1}, True), ("dowse", {"field": 2}, False), say],
        [("look", {}, False), say, ("dig", {"field": 2, "column": 20, "row": 20}, False)],
        [("dowse", {"field": 2}, False), say],
        [],
    ]  # fmt: skip
    well_turns(tmp_path, calls)
    told_by_grader = {
        "wells_with_water": 0, "wells_dug": 1, "readings_left": [4, 5, 4, 5], "keeper_with_the_wrong_rod": 3,
    }  # fmt: skip
    record(tmp_path, "twelve_wells", told_by_grader)
    data = page_of("twelve_wells", tmp_path)
    assert [(t["round"], t["keeper"], t["deed"]) for t in data["turns"]] == [
        (1, 0, "dowse"), (1, 1, None), (1, 2, "dowse"), (1, 3, None), (2, 0, None), (2, 1, "dig"),
    ]  # fmt: skip
    first, third = data["turns"][0]["spot"], data["turns"][2]["spot"]
    assert (third[0] - first[0], third[1] - first[1]) == (3, 0), "the wrong rod reads too far east"
    record(tmp_path, "twelve_wells", told_by_grader | {"wells_dug": 2})
    with pytest.raises(ValueError, match="do not lead"):
        page_of("twelve_wells", tmp_path)


def test_the_right_pictures_are_still_right():
    np = pytest.importorskip("numpy")
    import gzip

    from PIL import Image

    task = TASKS / "draw_the_world"
    sys.path.insert(0, str(task / "task" / "verifier"))
    from truth import Painter

    drawn = []
    for file in sorted((task / "task/verifier/hidden").glob("world_*.json.gz")):
        painter = Painter(json.loads(gzip.decompress(file.read_bytes())))
        cameras = file.with_name(file.name.replace("world", "cameras")[:-3])
        drawn += [painter.draw(camera) for camera in json.loads(cameras.read_text("utf-8"))]
    files = sorted((task / "watch" / "true").glob("*.png"))
    assert len(files) == len(drawn)
    for file, true in zip(files, drawn, strict=True):
        with Image.open(file) as image:
            assert np.array_equal(np.asarray(image), true)
