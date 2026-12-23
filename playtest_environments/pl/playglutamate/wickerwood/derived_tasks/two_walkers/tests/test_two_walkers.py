import asyncio
import copy
import json
import sys
from pathlib import Path

import pytest

TASK = Path(__file__).resolve().parent.parent / "task"
ENVIRONMENT = TASK.parents[2] / "environment"
FOLDERS = (ENVIRONMENT, TASK / "shared", TASK / "session", TASK / "verifier", TASK.parent / "baselines")
sys.path[:0] = [str(folder) for folder in FOLDERS]

import teams  # noqa: E402
from two_walkers_rules import (  # noqa: E402
    BARK,
    FIGHTS,
    FOES,
    KEEPER,
    LONGEST,
    LOOKOUT,
    NIGHT,
    SEASONS,
    TALK,
    TWIGS,
    WARDS,
    Team,
)
from two_walkers_session import Session  # noqa: E402
from two_walkers_verify import grade  # noqa: E402

from core.runner import TurnTaker  # noqa: E402
from interfaces import ToolCall  # noqa: E402

SOLUTION = json.loads((TASK / "solution" / "actions.json").read_text(encoding="utf-8"))


def use(session, player, tool, **arguments):
    return session.call(ToolCall(tool, arguments, player))


def text(result):
    return "\n".join(content.text for content in result.content)


@pytest.fixture
def graded(tmp_path):
    def run(record):
        file = tmp_path / "session.json"
        file.write_bytes(record if isinstance(record, bytes) else json.dumps(record).encode())
        return grade(file)

    return run


def solved(count=None):
    session = Session()
    for entry in SOLUTION[:count]:
        assert not session.call(ToolCall.from_json(entry)).is_error
    return session


def test_the_solution_wins_and_each_foe_counts(graded):
    verdict = graded(solved().export())
    assert (verdict.passed, verdict.reward) == (True, 1.0)
    assert 0 < verdict.metrics["characters_said_by_lookout"] <= TALK
    rewards = [graded(solved(count).export()).reward for count in range(len(SOLUTION) + 1)]
    assert rewards == sorted(rewards) and len(set(rewards)) == 13
    assert not graded(solved(len(SOLUTION) - 1).export()).passed


def same_for(player, change):
    """The player's own words for two truths that differ only in what the player must not know."""
    for count in range(len(SOLUTION)):
        session = solved(count)
        if session.team.turn_of != player:
            continue
        other = copy.deepcopy(session)
        change(other.team)
        yield text(use(session, player, "look")), text(use(other, player, "look"))


def other_season(team):
    team.season = SEASONS[(SEASONS.index(team.season) + 1) % 4]


def other_blows(team):
    for foe in team.foes:
        foe.blow = next(blow for blow in (*FOES[foe.name][1], 99) if blow != foe.blow)


def test_the_lookout_cannot_see_the_season_or_the_wards():
    def change(team):
        other_season(team)
        team.hands[KEEPER] = [4, 4, 4, 4]
        team.wards = [99, 99]
        team.left[KEEPER] = 1
        team._piles = [[], []]

    pairs = list(same_for(LOOKOUT, change))
    assert len(pairs) > 40 and all(one == two for one, two in pairs)


def test_the_keeper_cannot_see_the_blows_or_the_twigs():
    def change(team):
        other_blows(team)
        team.hands[LOOKOUT] = [("spring", 3)] * 4
        team.left[LOOKOUT] = 1
        team._piles = [[], []]

    pairs = list(same_for(KEEPER, change))
    assert len(pairs) > 20 and all(one == two for one, two in pairs)


def test_the_answers_to_a_play_give_nothing_away_either():
    session = solved(1)
    other = copy.deepcopy(session)
    other_blows(other.team)
    foe = session.team.foes[0].name
    for arguments in (
        {"cards": [{"card": 1, "foe": foe}], "message": "x" * 41},
        {"cards": [{"card": 9, "foe": foe}]},
        {"cards": [{"card": 1, "foe": foe}], "message": "su"},
    ):
        assert text(use(session, KEEPER, "play", **arguments)) == text(
            use(other, KEEPER, "play", **arguments)
        )


def test_what_one_does_cannot_move_the_luck_to_come():
    quiet, busy = Team(), Team()
    for _ in range(4):
        for team, plays in ((quiet, []), (busy, [(0, 0), (1, 0)])):
            team.bark = 1000
            for foe in team.foes:
                foe.bark = 1000
            team.speak("")
            team.play(plays)
            team.play(plays)
        assert (quiet.season, [f.blow for f in quiet.foes]) == (busy.season, [f.blow for f in busy.foes])


def test_out_of_turn_a_look_waits_and_a_play_is_refused_at_once():
    session = Session()
    assert use(session, KEEPER, "look").wait
    early = use(session, KEEPER, "play", cards=[])
    assert early.is_error and not early.wait and "not your turn" in text(early)
    assert session.export() == {"log": []}
    assert "speak comes first" in text(use(session, LOOKOUT, "play", cards=[]))


def test_words_are_limited():
    session = Session()
    assert f"at most {LONGEST}" in text(use(session, LOOKOUT, "speak", message="x" * (LONGEST + 1)))
    session.team.left[LOOKOUT] = 3
    assert "3 characters left" in text(use(session, LOOKOUT, "speak", message="four"))
    assert not use(session, LOOKOUT, "speak", message="two").is_error
    assert "'two'" in text(use(session, KEEPER, "look"))
    assert not use(session, KEEPER, "play", cards=[], message="su").is_error
    assert "not now" in text(use(session, LOOKOUT, "play", cards=[], message="hm"))


@pytest.mark.parametrize(
    "arguments",
    [
        {}, {"cards": None}, {"cards": [1]}, {"cards": [{"card": "1", "foe": "Bogling"}]},
        {"cards": [{"card": 0, "foe": "Bogling"}]}, {"cards": [{"card": True, "foe": "Bogling"}]},
        {"cards": [{"card": 1, "foe": "Stag"}]}, {"cards": [{"card": 1, "foe": ["Bogling"]}]},
        {"cards": [{"card": 1, "foe": "Bogling"}] * 2}, {"cards": [{"card": 1}]}, {"cards": [], "message": 5},
        {"cards": [{"card": n, "foe": "Bogling"} for n in (1, 2, 3)]},
    ],
)  # fmt: skip
def test_nonsense_is_refused_and_changes_nothing(arguments):
    session = solved(1)
    assert use(session, KEEPER, "play", **arguments).is_error
    assert len(session.export()["log"]) == 1


def test_two_separate_players_take_turns_through_the_real_turn_taker(graded):
    """Each player acts only on the text that they are shown, as an agent would."""

    class Seat:
        def __init__(self, session):
            self.session = session

        async def call(self, call):
            return self.session.call(call)

        async def leave(self, player):
            self.session.leave(player)

    session = Session()
    turns = TurnTaker(Seat(session))

    async def follow(player):
        shown = text(await turns.call(player, "look", {}))
        for entry in (e for e in SOLUTION if e["player"] == player):
            assert "Now call" in shown and ("You are the Lookout" in shown) == (player == LOOKOUT)
            shown = text(await turns.call(player, entry["tool"], entry["arguments"]))
        await turns.leave(player)
        return text(await turns.call(player, "look", {}))

    async def both():
        async with asyncio.timeout(20):
            return await asyncio.gather(follow(KEEPER), follow(LOOKOUT))

    assert all("You are through" in end for end in asyncio.run(both()))
    assert graded(session.export()).passed


@pytest.mark.parametrize("gone", [LOOKOUT, KEEPER])
def test_the_other_can_go_on_alone_but_the_run_still_ends(gone, graded):
    session = Session()
    session.leave(gone)
    for _ in range(3 * NIGHT):
        if session.team.status != "playing":
            break
        other = 1 - gone
        assert session.team.turn_of == other
        if session.team.stage == "speak":
            use(session, other, "speak", message="")
        else:
            use(session, other, "play", cards=[])
    assert session.team.status == "lost"
    assert not graded(session.export()).passed


def test_nobody_loops_when_both_have_stopped():
    session = Session()
    session.leave(LOOKOUT)
    session.leave(KEEPER)
    assert session.team.status == "lost"


@pytest.mark.parametrize(
    "log",
    [
        None, 1, [1], [{}], [{"message": 1}], [{"message": "x" * 41}], [{"message": "", "plays": []}],
        [{"message": ""}, {"message": ""}], [{"message": ""}, {"message": "", "plays": [[0, 9]]}],
        [{"message": ""}, {"message": "", "plays": [[0, 0], [0, 1]]}],
        [{"message": ""}, {"message": "", "plays": [1]}], [{"message": ""}] * 181,
        [{"message": ""}, {"message": "", "plays": []}, {"message": "hi", "plays": []}],
    ],
)  # fmt: skip
def test_a_forged_record_gets_nothing(graded, log):
    verdict = graded({"log": log})
    assert (verdict.passed, verdict.reward) == (False, 0.0)


@pytest.mark.parametrize("record", [b"", b"{", b"[" * 100_000, [], {}])
def test_an_unreadable_record_gets_nothing(graded, record):
    assert graded(record).reward == 0


def test_talking_decides_and_nobody_wins_alone():
    """A part of the table in the README."""
    seeds = range(1001, 1041)
    won = {name: sum(teams.play(name, seed).status == "won" for seed in seeds) for name in teams.NAMES}
    assert won["random"] == won["alone, knowing all"] == 0
    assert won["short"] == won["everything"] >= 3 * max(won["silent"], won["wordy"])
    here = {name: teams.play(name, 48).fight for name in ("silent", "wordy", "short")}
    assert here == {"silent": 3, "wordy": 3, "short": 6}


def test_the_prompt_tells_the_truth():
    prompt = (TASK / "instruction.md").read_text(encoding="utf-8")
    for name, (bark, blows) in FOES.items():
        assert f"| {name} | {bark} | {', '.join(map(str, blows))} |" in prompt
    assert {name for fight in FIGHTS for name in fight} == set(FOES)
    assert f"with {BARK} bark" in prompt and f"After {NIGHT} rounds" in prompt
    assert f"**Each of you has {TALK} characters" in prompt and f"at most {LONGEST} in one message" in prompt
    assert ", ".join(map(str, WARDS[:-1])) + f" and {WARDS[-1]}" in prompt and len(TWIGS) == 12
