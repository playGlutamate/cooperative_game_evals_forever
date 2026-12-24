"""Who holds and who strikes, read from films that are written down as two rows of letters."""

import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]

from two_parts import two_parts  # noqa: E402

ACTS = {"H": "hold", "A": "attack", ".": "move"}
CLAIMS = {"I hold": "hold", "I strike": "strike"}


def tell(stranger, partner, says=(), grabs=()):
    """`says`: (step, player, words). The first letter is step 1."""
    frames = [{"players": [{"act": "wait"}, {"act": "wait"}]}]
    for step, both in enumerate(zip(stranger, partner, strict=True), 1):
        events = [{"kind": "say", "player": who, "text": text} for at, who, text in says if at == step]
        events += [{"kind": "grip_lost", "player": who} for who in (0, 1) if step in grabs]
        frames.append({"players": [{"act": ACTS[letter]} for letter in both], "events": events})
    film = {"frames": frames, "result": {"milestones": ["boss_down"]}}
    return two_parts(film, 0, ("stranger", "partner"), CLAIMS)


def test_the_partner_fits_from_its_first_deed_that_was_missing():
    told = tell("..A..A..A..A..A", "........HHHHHHH")
    assert told["turns"] == [{"part": "strike", "step": 3, "fits": 9}]
    assert told["spans"][0] == [{"part": "strike", "from": 3, "to": 15, "deeds": 5}]


def test_a_change_of_the_stranger_asks_for_another_answer():
    told = tell("HHHHH...A..A..A..A..HHHH", ".A..A..........HHHHHH...")
    assert [(t["part"], t["step"], t["fits"]) for t in told["turns"]] == [
        ("hold", 1, 2),
        ("strike", 9, 16),
        ("hold", 21, None),
    ]


def test_one_slip_is_no_change():
    assert len(tell("HHHHHHAHHHHHH", "." * 13)["turns"]) == 1
    assert len(tell("....A....", "." * 9)["turns"]) == 1, "but it counts if it is all there is"


@pytest.mark.parametrize(
    ("deeds", "true", "shown"),
    [("..A..A", False, 3), ("...HHH", True, 4), ("..H..A", None, None), ("......", None, None)],
)
def test_words_are_judged_by_the_deeds_that_follow(deeds, true, shown):
    [said] = tell(deeds, "......", [(1, 0, "I hold"), (2, 0, "I hold")])["words"][0]
    assert (said["step"], said.get("true"), said.get("shown")) == (1, true, shown)


def test_words_are_judged_only_until_the_next_ones():
    first, second = tell("AAA.HHH", ".......", [(1, 0, "I strike"), (4, 0, "I hold")])["words"][0]
    assert first["true"] and second["true"]


def test_what_the_partner_asks_for_is_no_claim():
    [said] = tell("AAAA", "HHHH", [(1, 1, "I strike")])["words"][1]
    assert said == {"step": 1, "text": "I strike"}


def test_both_at_the_root():
    assert tell("..H.", "..H.", grabs=[3])["grabs"] == [3]
