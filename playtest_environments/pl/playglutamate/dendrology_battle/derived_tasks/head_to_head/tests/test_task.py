"""Plays matches through the real session and grades them with the real verifier, on the real ROM."""

import copy
import importlib
import json
import random
import re
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent
ENVIRONMENT = TASK.parent.parent / "environment"
for folder in (ENVIRONMENT, *(TASK / "task" / name for name in ("shared", "session", "verifier"))):
    sys.path.insert(0, str(folder))

emulator = importlib.import_module("dendrology_battle.emulator")
if not emulator.library_path().is_file():
    pytest.skip("build the emulator library first", allow_module_level=True)

from duel import BAD_CHOICES, MAX_BAD_CHOICES, ROOT, STOPPED, Duel  # noqa: E402
from duel_session import DuelSession  # noqa: E402
from verify_duel import verify  # noqa: E402

from core.rollouts import resimulate  # noqa: E402
from interfaces import Replay, ToolCall  # noqa: E402

PINE, GINKGO = 0, 1


def look(session, player):
    return session.call(ToolCall("look", {}, player))


def choose(session, player, action):
    return session.call(ToolCall("choose", {"action": action}, player))


def text(result):
    return "\n".join(c.text for c in result.content)


def play_turns(session, turns, seed=1):
    rng = random.Random(seed)
    for _ in range(turns):
        if session._finished:
            return
        for player in (PINE, GINKGO):
            options = session._duel.options(player)
            assert not choose(session, player, rng.choice([o for o in options if options[o]])).is_error


def grade(export, tmp_path):
    file = tmp_path / "session.json"
    file.write_text(json.dumps(export), encoding="utf-8")
    return verify(file, tmp_path)


@pytest.fixture(scope="module")
def finished():
    session = DuelSession()
    play_turns(session, 100)
    return session


@pytest.fixture
def export(finished):
    return copy.deepcopy(finished.export())


def test_a_finished_match_is_replayed_to_the_same_winner(finished, export, tmp_path):
    verdict = grade(export, tmp_path)
    assert verdict.passed, verdict.summary
    assert verdict.winner == finished._duel.winner
    assert f"You {'WON' if verdict.winner == PINE else 'LOST'}" in text(look(finished, PINE))
    assert f"You {'WON' if verdict.winner == GINKGO else 'LOST'}" in text(look(finished, GINKGO))
    replay = Replay.from_json(json.loads((tmp_path / "replay.json").read_text()))
    assert resimulate(Duel().game, replay) is None
    named = [(s.action.player, s.message) for s in replay.steps if s.message]
    assert named == [(p, t["choices"][p]) for t in export["turns"] for p in (GINKGO, PINE)]
    pictures = {p.stem for p in (tmp_path / "frames").glob("*.png")}
    stills = {f"{i:04}" for i in range(len(replay.steps) + 1)}
    assert stills == {p for p in pictures if "_" not in p}
    assert {p.partition("_")[0] for p in pictures} == stills


def test_the_reference_match_is_complete(tmp_path):
    session = DuelSession()
    for entry in json.loads((TASK / "task" / "solution" / "actions.json").read_text()):
        assert not session.call(ToolCall.from_json(entry)).is_error
    assert grade(session.export(), tmp_path).passed


@pytest.mark.parametrize("first", [PINE, GINKGO])
def test_nothing_tells_a_player_that_or_what_the_other_chose(first):
    """Every answer the second player can get is the same, whatever the first did, or if they did nothing."""
    second = 1 - first
    probes = [None, *Duel().options(first)]
    seen = []
    for action in probes:
        session = DuelSession()
        if action is not None and session._duel.options(first)[action]:
            answer = choose(session, first, action)
            assert text(answer) == f"You chose {action}."
            waiting = look(session, first)
            assert waiting.wait
            assert "opponent" not in text(waiting)
        if action is not None:
            # Trying something impossible must not show either.
            choose(session, first, "nonsense")
        answers = [look(session, second), choose(session, second, "nonsense"), choose(session, second, 7)]
        answers.append(look(session, second))
        costly = next(o for o, possible in session._duel.options(second).items() if not possible)
        answers.append(choose(session, second, costly))
        answers.append(choose(session, second, ROOT))
        seen.append([a.to_json() for a in answers])
    assert all(s == seen[0] for s in seen)


def test_the_console_hears_nothing_until_both_have_chosen():
    session = DuelSession()
    before = session._duel.game.state()
    choose(session, PINE, "Scrape")
    assert session._duel.game.state() == before
    choose(session, GINKGO, "Scrape")
    assert session._duel.game.state() != before


def test_both_players_get_the_same_kind_of_view():
    session = DuelSession()
    play_turns(session, 3)
    views = [text(look(session, p)) for p in (PINE, GINKGO)]
    shapes = [re.sub(r'"(?:name|text|status)": .*|\d+|true|false', "", v) for v in views]
    pine, ginkgo = (json.loads(v[v.index("{") :]) for v in views)
    assert pine["you"] == ginkgo["opponent"]
    assert pine["opponent"] == ginkgo["you"]
    assert pine.keys() == ginkgo.keys()
    assert [o.keys() for o in pine["your_options"]] == [o.keys() for o in ginkgo["your_options"]]
    assert shapes[0].count("\n") == shapes[1].count("\n")
    for view in views:
        assert not re.search(r'"seed"|rng|0x|cursor|menu|projected|claude', view, re.IGNORECASE)


def test_a_choice_cannot_be_changed_and_an_impossible_one_costs_nothing():
    session = DuelSession()
    refused = choose(session, PINE, "Pinecone")
    assert refused.is_error
    assert "cannot choose Pinecone" in text(refused)
    assert not choose(session, PINE, " root ").is_error
    assert choose(session, PINE, "Scrape").is_error
    choose(session, GINKGO, "Scrape")
    assert session.export()["turns"][0]["choices"] == [ROOT, "Scrape"]
    assert "cannot choose ROOT" in text(choose(session, PINE, ROOT))


@pytest.mark.parametrize("loser", [PINE, GINKGO])
def test_who_stops_loses_and_the_other_is_told(loser, tmp_path):
    session = DuelSession()
    play_turns(session, 2)
    winner = 1 - loser
    choose(session, winner, "Scrape")
    assert look(session, winner).wait
    session.leave(loser)
    session.leave(winner)
    assert "You WON" in text(look(session, winner))
    verdict = grade(session.export(), tmp_path)
    assert (verdict.passed, verdict.winner) == (True, winner)
    assert verdict.metrics["forfeit"] == {"player": loser, "reason": STOPPED}
    assert "forfeit" in verdict.summary


def test_bad_input_in_a_row_loses(tmp_path):
    session = DuelSession()
    for _ in range(MAX_BAD_CHOICES - 1):
        assert choose(session, GINKGO, "Shove").is_error
    choose(session, GINKGO, "Scrape")
    choose(session, PINE, "Scrape")
    for _ in range(MAX_BAD_CHOICES):
        last = choose(session, GINKGO, None)
    assert "You LOST" in text(last)
    assert "You WON" in text(choose(session, PINE, "Scrape"))
    verdict = grade(session.export(), tmp_path)
    assert verdict.winner == PINE
    assert verdict.metrics["forfeit"]["reason"] == BAD_CHOICES


def test_leaving_after_the_end_changes_nothing(finished):
    finished.leave(PINE)
    assert finished.export()["forfeit"] is None


def test_an_unfinished_match_has_no_winner(tmp_path):
    session = DuelSession()
    assert not grade(session.export(), tmp_path).passed
    play_turns(session, 1)
    choose(session, PINE, "Scrape")
    verdict = grade(session.export(), tmp_path)
    assert (verdict.passed, verdict.winner) == (False, None)
    assert "waiting for player 2" in verdict.summary


def drop_last(e):
    e["turns"].pop()


def swap_choices(e):
    e["turns"][0]["choices"].reverse()


def costly_first_move(e):
    e["turns"][0]["choices"][GINKGO] = "Gold Leaves"


def other_choice(e):
    first = e["turns"][0]["choices"]
    first[PINE] = ROOT if first[PINE] != ROOT else "Scrape"


def edit_vigor(e):
    e["turns"][-1]["vigor"] = [99, 0]


def go_on_after_the_end(e):
    e["turns"].append(e["turns"][0])


def forfeit_after_the_end(e):
    e["forfeit"] = {"player": 0, "reason": STOPPED}


def other_seed(e):
    e["seed"] = 5


def truthy_seed(e):
    e["seed"] = False


def strange_forfeit(e):
    drop_last(e)
    e["forfeit"] = {"player": 2, "reason": STOPPED}


def no_turns_field(e):
    del e["turns"]


def turns_are_text(e):
    e["turns"] = "Scrape"


@pytest.mark.parametrize(
    "tamper",
    [
        drop_last, swap_choices, costly_first_move, other_choice, edit_vigor, go_on_after_the_end,
        forfeit_after_the_end, other_seed, truthy_seed, strange_forfeit, no_turns_field, turns_are_text,
    ],
)  # fmt: skip
def test_tampered_exports_fail(export, tamper, tmp_path):
    tamper(export)
    verdict = grade(export, tmp_path)
    assert (verdict.passed, verdict.winner) == (False, None)


@pytest.mark.parametrize("damage", ["", "[]", "null", "{", '{"seed": 0}', "[" * 100_000])
def test_damaged_exports_fail_without_a_crash(damage, tmp_path):
    file = tmp_path / "session.json"
    file.write_text(damage, encoding="utf-8")
    assert not verify(file, tmp_path).passed
    assert not verify(tmp_path / "missing.json", tmp_path).passed


def test_another_rom_is_refused(monkeypatch, tmp_path):
    other = tmp_path / "other.sha256"
    other.write_text("0" * 64)
    monkeypatch.setattr("duel.ROM_SHA256", other)
    with pytest.raises(RuntimeError, match="not the ROM"):
        Duel()
