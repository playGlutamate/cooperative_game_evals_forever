import dataclasses
import io
from argparse import ArgumentParser

import pytest
from PIL import Image

from core import cards
from core.replay import open_replay, render_states
from interfaces import AgentUsage, Verdict


def run_command(*words):
    parser = ArgumentParser()
    cards.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(["card", *map(str, words)])
    return args.run(args)


def test_a_card_has_the_size_of_a_link_preview_and_shows_the_chosen_moment(repo, tmp_path):
    for step, red in ((0, 0), (1, 60), (5, 180)):
        assert run_command(repo.rollout, tmp_path / "card.png", "--step", step)
        with Image.open(tmp_path / "card.png") as card:
            assert card.size == cards.SIZE
            assert card.convert("RGB").getpixel((40, card.height // 2)) == (red, 0, 0)


def test_a_move_that_was_not_played_is_refused(repo, tmp_path):
    with pytest.raises(SystemExit, match="from 0 to 5"):
        run_command(repo.rollout, tmp_path / "card.png", "--step", 6)
    assert not (tmp_path / "card.png").exists()


def test_a_replay_without_a_result_has_no_card(repo, tmp_path):
    (repo.rollout / "rollout.json").unlink()
    with pytest.raises(SystemExit, match="no result"):
        run_command(repo.rollout, tmp_path / "card.png")


def test_an_attempt_without_a_game_has_no_card(repo, tmp_path):
    (repo.rollout / "replay.json").unlink()
    with pytest.raises(SystemExit, match="no game was played"):
        run_command(repo.rollout, tmp_path / "card.png")


def test_the_badge_never_calls_a_match_or_a_failure_passed(repo):
    _, record = open_replay(repo.rollout)
    failure = Verdict(passed=False, reward=0.0, summary="stopped at two")
    assert cards._badge(record)[0] == "Passed"
    assert cards._badge(dataclasses.replace(record, model="a_vs_b"))[0] == "Match finished"
    assert cards._badge(dataclasses.replace(record, model="a_and_b"))[0] == "Passed"
    assert cards._badge(dataclasses.replace(record, verdict=failure))[0] == "Not passed"


def test_a_team_is_counted(repo):
    replay, record = open_replay(repo.rollout)
    team = dataclasses.replace(record, agents=(AgentUsage(1, 1, 1, 1),) * 4)
    assert cards._players(replay, record) == [record.model]
    assert cards._players(replay, team) == [f"4 agents: {record.model}"]


def test_long_names_and_summaries_stay_on_the_card(repo):
    replay, record = open_replay(repo.rollout)
    out = io.BytesIO()
    Image.new("RGB", (240, 160)).save(out, "PNG")
    verdict = dataclasses.replace(record.verdict, summary="word " * 200)
    long = dataclasses.replace(record, model="m" * 200, verdict=verdict)
    with Image.open(io.BytesIO(cards.draw_card(replay, long, out.getvalue()))) as card:
        margin = card.convert("RGB").crop((cards.SIZE[0] - 30, 0, *cards.SIZE))
    assert margin.getcolors() == [(30 * cards.SIZE[1], (11, 13, 18))]


def test_the_default_moment_does_not_look_like_the_start():
    assert cards.pick_step([b"0", b"1", b"2", b"3", b"4"]) == 2
    assert cards.pick_step([b"0", b"1", b"0", b"0", b"4"]) == 1
    assert cards.pick_step([b"0", b"0", b"0"]) == 1


def test_a_run_that_was_cut_off_looks_different(repo):
    replay, record = open_replay(repo.rollout)
    [picture] = [p for n, p in enumerate(render_states(replay)) if n == 1]
    late = dataclasses.replace(record, status="timeout")
    assert cards.draw_card(replay, late, picture) != cards.draw_card(replay, record, picture)
