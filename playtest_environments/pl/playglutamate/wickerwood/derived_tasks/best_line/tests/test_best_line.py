import json
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
sys.path[:0] = [str(p) for p in (ENVIRONMENT, TASK / "verifier", TASK / "solution")]
sys.setrecursionlimit(10_000)

from line_verify import BadLine, bark_kept, grade, set_up, shown  # noqa: E402
from plan import Planner  # noqa: E402
from wickerwood.cards import CARDS, FOES  # noqa: E402

DATA = json.loads((TASK / "shared" / "fights.json").read_text(encoding="utf-8"))
FIGHTS = {fight["id"]: fight for fight in DATA["fights"]}
BEST = json.loads((TASK / "verifier" / "best.json").read_text(encoding="utf-8"))
SOLVED = {key: Planner(DATA["cards"], fight).solve() for key, fight in FIGHTS.items()}
LINES = {key: line for key, (_, line) in SOLVED.items()}


@pytest.fixture
def graded(tmp_path):
    def run(lines):
        file = tmp_path / "lines.json"
        file.write_bytes(lines if isinstance(lines, bytes) else json.dumps(lines).encode())
        return grade(file, DATA["fights"], BEST)

    return run


def engine_best(fight):
    """Every line of the game's own engine. Fails if one would shuffle, because nobody could foresee that."""
    known = {}

    def look(game):
        if game.phase == "lost":
            return -1
        if game.fight is None:
            return game.bark
        if game.fight.turn > fight["turns"]:
            return -1
        saved = game.to_json()
        saved["fight"]["hand"].sort()
        for ignored in ("spent", "gone"):
            saved["fight"][ignored] = []
        key = repr((saved["bark"], saved["fight"]))
        if key not in known:
            best = -1
            for option in game.options():
                after = game.copy()
                after.pick(option)
                in_time = after.fight is not None and after.fight.turn <= fight["turns"]
                assert not in_time or after.rolls == game.rolls, "a line shuffles"
                best = max(best, look(after))
            known[key] = best
        return known[key]

    return look(set_up(fight))


@pytest.mark.parametrize("key", list(FIGHTS))
def test_two_searches_with_two_simulators_agree(key):
    most, line = SOLVED[key]
    assert most == BEST[key] == bark_kept(FIGHTS[key], line) == engine_best(FIGHTS[key])


def test_the_file_says_what_the_game_says():
    for name, card in DATA["cards"].items():
        [real] = [c for c in CARDS.values() if c.name == name]
        assert (card["sap"], card["season"] or "", card["aimed"], card["once"]) == (
            real.cost, real.season, real.aimed, real.once,
        )  # fmt: skip
        assert [tuple(e) for e in card["does"]] == list(real.does)
        assert [tuple(e) for e in card["bloom"]] == list(real.bloom)
    for fight in FIGHTS.values():
        assert {name for name in fight["cards"]} <= set(DATA["cards"])
        assert {foe["name"] for foe in fight["foes"]} <= {foe.name for foe in FOES.values()}
        assert len({foe["name"] for foe in fight["foes"]}) == len(fight["foes"])


def test_the_prompt_explains_every_effect_and_gives_no_answer():
    text = (TASK / "instruction.md").read_text(encoding="utf-8")
    effects = {e[0] for card in DATA["cards"].values() for e in [*card["does"], *card["bloom"]]}
    effects |= {e[0] for f in FIGHTS.values() for foe in f["foes"] for move in foe["plan"] for e in move}
    assert all(f"`{effect}`" in text for effect in effects)
    example = json.loads(re.search(r"```json\n(.*?)```", text, re.DOTALL)[1])
    with pytest.raises(BadLine):
        bark_kept(FIGHTS["1"], example["1"])
    copied = [x for x in (TASK / "workspace" / "Dockerfile").read_text("utf-8").splitlines() if "COPY" in x]
    assert len(copied) == 1 and copied[0].endswith("fights.json /workspace/fights.json")


def test_the_best_lines_pass_and_each_fight_counts_by_itself(graded):
    verdict = graded(LINES)
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    half = graded({key: LINES[key] for key in ("1", "2", "3")})
    assert (half.passed, half.reward) == (False, 0.5)
    assert [c.detail for c in half.checks][3:] == ["no line"] * 3


def test_a_win_with_less_bark_is_worth_one_half(graded):
    planner = Planner(DATA["cards"], FIGHTS["3"])
    planner.best = lambda state, search=planner.best: search(state)
    worse = next(line for line in _wins(planner) if 0 < bark_kept(FIGHTS["3"], line) < BEST["3"])
    verdict = graded({**LINES, "3": worse})
    assert not verdict.passed and verdict.reward == round(5.5 / 6, 3)
    assert "more is possible" in verdict.checks[2].detail


def _wins(planner):
    """Lines that win, each with one play at the start that is not the best."""
    foes = [foe["name"] for foe in planner.fight["foes"]]
    assert foes
    line = LINES[planner.fight["id"]]
    for drop in range(len(line)):
        shorter = [play for n, play in enumerate(line) if n != drop]
        try:
            bark_kept(planner.fight, shorter)
        except BadLine:
            continue
        yield shorter


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ([], "stops before"),
        ("end", "not a list"),
        ([["end"]], "play 1 is not text"),
        (["Whole Year > Fog Weasel"], "not in the hand"),
        (["Bark Up", "Bark Up", "Bark Up", "Bark Up"], "not in the hand"),
        (["Swarm"], "without naming a foe"),
        (["Swarm > Bogling"], "without naming a foe"),
        (["Bark Up > Fog Weasel"], "not aimed at anyone"),
        (["Old Growth > Fog Weasel", "Bark Up"], "without enough sap"),
        (["end", "end"], "still stand"),
        (["end"] * 201, "not a list"),
    ],
)
def test_a_wrong_line_is_explained(line, problem):
    with pytest.raises(BadLine, match=problem):
        bark_kept(FIGHTS["1"], line)


@pytest.mark.parametrize("more", [["end"], ["Sunlash > Nobody"], [None, 7]])
def test_what_comes_after_the_win_is_ignored(graded, more):
    assert graded({key: [*line, *more] for key, line in LINES.items()}).passed


def test_the_lines_are_kept_for_the_page_without_breaking_on_bad_ones():
    fights = DATA["fights"]
    broken = {
        **LINES,
        "2": ["\ud800"],
        "3": "end",
        "4": [7],
        "5": ["x" * 61],
        "6": ["end"] * 201,
        "7": ["end"],
    }
    kept = json.loads(shown(broken, fights).encode())
    assert kept == {"1": LINES["1"], "2": ["\ud800"]}


def test_falling_is_a_loss():
    with pytest.raises(BadLine, match="you fall"):
        bark_kept({**FIGHTS["6"], "bark": 5}, ["end"] * 4)


@pytest.mark.parametrize(
    "lines", [b"", b"{", b"[]", b"[" * 100_000, b"\xff", b"x" * 200_000, {}, {"1": None}]
)
def test_unreadable_lines_score_nothing(graded, lines):
    verdict = graded(lines)
    assert (verdict.passed, verdict.reward) == (False, 0.0)


def test_a_link_is_not_followed(tmp_path):
    real, link = tmp_path / "real.json", tmp_path / "lines.json"
    real.write_text(json.dumps(LINES), encoding="utf-8")
    link.symlink_to(real)
    assert grade(link, DATA["fights"], BEST).reward == 0
