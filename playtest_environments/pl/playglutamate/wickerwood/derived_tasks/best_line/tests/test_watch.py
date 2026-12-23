"""The page that shows an attempt, made from made-up lines in a temporary folder."""

import json
import runpy
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
PAGE = runpy.run_path(str(TASK / "watch" / "page.py"))
FIGHTS = json.loads((TASK / "task" / "shared" / "fights.json").read_text("utf-8"))["fights"]
BEST = json.loads((TASK / "watch" / "best_lines.json").read_text("utf-8"))
NASTY = "</script>\ud800"


def told(folder, lines):
    verdict = {"passed": False, "checks": [{"name": "fight 1", "passed": False, "detail": NASTY}]}
    (folder / "rollout.json").write_text(json.dumps({"verdict": verdict}), encoding="utf-8")
    if lines is not None:
        (folder / "shown").mkdir()
        (folder / "shown" / "lines.json").write_text(json.dumps(lines), encoding="utf-8")
    page = PAGE["page_of"](folder, "nobody")
    page.encode()  # a broken letter in an answer must not stop the page
    assert "</script>\\" not in page
    return json.loads(page.split('id="told">', 1)[1].split("</script>", 1)[0])


def test_the_best_lines_keep_the_most_bark():
    grader = runpy.run_path(str(TASK / "task" / "verifier" / "line_verify.py"))
    most = json.loads((TASK / "task" / "verifier" / "best.json").read_text("utf-8"))
    assert {f["id"]: grader["bark_kept"](f, BEST[f["id"]]) for f in FIGHTS} == most


def test_a_line_is_shown_as_far_as_it_can_be_played(tmp_path):
    lines = {"1": [NASTY, "end"], "2": BEST["2"][:3], "3": [*BEST["3"], "end", "end"], "5": ["end"] * 4}
    fights = {fight["id"]: fight for fight in told(tmp_path, lines)["fights"]}
    assert fights["1"]["given"] == [] and fights["1"]["detail"] == NASTY
    assert fights["2"]["given"] == BEST["2"][:3]
    assert fights["3"]["given"] == BEST["3"], "what comes after the win is left out"
    assert fights["5"]["given"] == ["end"] * 3, "the walker falls"
    assert "given" not in fights["4"]
    assert all(fight["best"] == BEST[number] for number, fight in fights.items())


def test_an_attempt_without_lines_has_a_page_too(tmp_path):
    assert not any("given" in fight for fight in told(tmp_path, None)["fights"])
