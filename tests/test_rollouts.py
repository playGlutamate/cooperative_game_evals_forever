import argparse
import dataclasses
import json

import pytest

from core import rollouts, tasks
from core.probes import UnavailableError, probe_environment
from interfaces import PlayerModel, Status, Verdict
from tests.conftest import MODEL, RUN_ID, left_out, make_record, play, write_json


def failures():
    return [check.name for _, checks in rollouts.validate() for check in checks if not check.passed]


def run_command(*words):
    parser = argparse.ArgumentParser()
    rollouts.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(words)
    return args.run(args)


def test_only_problems_are_shown_unless_asked(repo, capsys):
    assert run_command("validate")
    assert capsys.readouterr().out == "1 checked, 0 failed. 1 replays were played again, move by move\n"
    write_json(repo.rollout / "rollout.json", make_record(repo.task, has_replay=False))
    assert not run_command("validate")
    out = capsys.readouterr().out
    assert "FAIL has_replay is accurate" in out and "ok  " not in out and RUN_ID in out


def test_a_good_rollout_passes(repo, capsys):
    assert run_command("validate", "--all")
    out = capsys.readouterr().out
    assert "replay plays back identically 5 steps" in out
    assert "1 checked, 0 failed" in out


def test_records_round_trip(repo):
    record = make_record(repo.task)
    assert rollouts.parse_record(record.to_json()) == record
    with pytest.raises(ValueError, match="status"):
        rollouts.parse_record({**record.to_json(), "status": "great"})


@pytest.mark.parametrize(
    ("changes", "failure"),
    [
        ({"model": "other"}, "folders match"),
        ({"run_id": "other"}, "folders match"),
        ({"task": "someone/counter/count_together"}, "task matches"),
        ({"task_hash": "sha256:old"}, "task is current"),
        ({"has_replay": False}, "has_replay is accurate"),
    ],
)
def test_a_wrong_record_fails(repo, changes, failure):
    write_json(repo.rollout / "rollout.json", make_record(repo.task, **changes))
    assert failures() == [failure]


@pytest.mark.parametrize("text", ["{", "[]", "{}", '{"schema": "cge-rollout/1"}'])
def test_damaged_files_fail_without_crashing(repo, text):
    (repo.rollout / "replay.json").write_text(text, encoding="utf-8")
    assert failures() == ["replay is readable"]
    (repo.rollout / "rollout.json").write_text(text, encoding="utf-8")
    assert failures() == ["rollout.json is readable"]


def test_misplaced_files_and_broken_tasks_are_reported(repo):
    (repo.rollout.parent / "rollout.json").write_text("{}", encoding="utf-8")
    assert failures() == ["files are in <model>/<run_id>/"]
    (repo.rollout.parent / "rollout.json").unlink()
    (repo.task.directory / "task.toml").write_text("", encoding="utf-8")
    assert failures() == ["task loads"]


def test_playback_finds_the_first_difference(repo):
    good = play(repo.game, ["add", "pass", "add"])
    assert rollouts.resimulate(repo.game, good) is None
    steps = list(good.steps)
    steps[1] = dataclasses.replace(steps[1], state={"count": 2})
    forged = dataclasses.replace(good, steps=tuple(steps))
    assert rollouts.resimulate(repo.game, forged) == "step 2 (pass) differs in count"
    steps[1] = dataclasses.replace(steps[1], state={})
    hidden = dataclasses.replace(good, steps=tuple(steps))
    assert rollouts.resimulate(repo.game, hidden) == "step 2 (pass) differs in count"
    claimed = dataclasses.replace(good, outcome=Status.WON)
    assert "outcome is playing" in rollouts.resimulate(repo.game, claimed)
    out_of_moves = dataclasses.replace(good, outcome=Status.LOST)
    assert rollouts.resimulate(repo.game, out_of_moves) is None


def test_playback_can_start_anywhere_or_be_skipped(repo, capsys):
    won = play(repo.game, ["add", "add", "add"])
    later = dataclasses.replace(won, initial_state=won.steps[1].state, steps=won.steps[2:])
    write_json(repo.rollout / "replay.json", later)
    assert failures() == []
    modified = dataclasses.replace(later, outcome=Status.WON, meta={"resimulate": False})
    write_json(repo.rollout / "replay.json", modified)
    assert run_command("validate", "--all")
    said = capsys.readouterr().out
    assert "SKIPPED" in said
    assert "0 replays were played again, move by move\n1 replays cannot be played again" in said


# Joined at run time so that secret scanners do not trip over this file.
@pytest.mark.parametrize(
    ("leak", "kind"),
    [
        ("/Users/" + "someone/project", "home path"),
        ("/home/" + "someone/.ssh", "home path"),
        ("write to someone" + "@mail.test", "email address"),
        ("someone" + "@mail.test", "email address"),
        ("sk-" + "ant-api03-" + "a" * 30, "API key or token"),
        ("ghp" + "_" + "a" * 36, "API key or token"),
        ("AKIA" + "A" * 16, "API key or token"),
        ("Authorization: Bearer " + "a" * 30, "API key or token"),
        ('{\\"api_key\\": \\"' + "a" * 24, "API key or token"),
        ("-----BEGIN " + "PRIVATE KEY-----", "API key or token"),
    ],
)
def test_private_data_is_found_but_not_repeated(repo, leak, kind):
    (repo.rollout / "transcript.jsonl").write_text(json.dumps({"text": "\n" + leak}) + "\n", encoding="utf-8")
    assert rollouts.scan_private(repo.rollout) == [f"transcript.jsonl:1 {kind}"]


def test_ordinary_text_is_not_private(repo):
    text = '{"output_tokens": 12345, "level": "..@.", "path": "/workspace/a.py", "to": "me@example.com"}'
    (repo.rollout / "transcript.jsonl").write_text(text, encoding="utf-8")
    assert rollouts.scan_private(repo.rollout) == []
    code = json.dumps({"text": "import pytest\n@pytest.mark.parametrize"})
    (repo.rollout / "transcript.jsonl").write_text(code, encoding="utf-8")
    assert rollouts.scan_private(repo.rollout) == []


def test_the_catalog_can_be_filtered(repo):
    catalog = rollouts.load_catalog()
    assert [e.id for e in catalog.environments] == ["someone/counter"]
    assert [r.record.run_id for r in catalog.rollouts] == [RUN_ID]
    assert catalog.select(task="count_up", model="test", capability="interactive_rule_discovery").rollouts
    assert not catalog.select(model="other").rollouts
    together = catalog.select(capability="multi_agent_coordination")
    assert [t.path.name for t in together.tasks] == ["count_together"]
    assert not together.rollouts
    assert not catalog.select(task="nothing").environments


def test_the_catalog_opens_replays_and_transcripts(repo):
    [posted] = rollouts.load_catalog().rollouts
    assert posted.replay().outcome is Status.WON
    assert posted.transcripts() == [[{"role": "assistant", "text": "I add."}]]


def test_the_leaderboard_counts_only_the_current_task(repo, capsys):
    assert run_command("catalog")
    assert capsys.readouterr().out.splitlines() == [
        "| Model | Harness | count_together | count_up | Total |",
        "|---|---|---|---|---|",
        f"| {MODEL} | claude-agent-sdk | - | 1/1 | 1/1 |",
    ]
    (repo.task.directory / "instruction.md").write_text("Changed.", encoding="utf-8")
    assert MODEL not in rollouts.load_catalog().leaderboard()
    assert run_command("catalog", "--json")
    data = json.loads(capsys.readouterr().out)
    assert data["rollouts"][0]["current"] is False
    assert data["rollouts"][0]["path"].startswith("playtest_environments/so/someone/counter/derived_tasks/")


def test_a_regraded_record_keeps_its_history(repo):
    record = dataclasses.replace(rollouts.load_record(repo.rollout), regraded_from="0.9.0")
    assert rollouts.parse_record(json.loads(json.dumps(record.to_json()))) == record


def test_records_from_before_seats_existed_still_load(repo):
    data = rollouts.load_record(repo.rollout).to_json()
    del data["players"], data["verdict"]["winner"]
    record = rollouts.parse_record(data)
    assert (record.players, record.verdict.winner) == ((), None)


def post_match(task, models, seat_of_winner, *, passed=True):
    label = "_vs_".join(models)
    folder = task.rollouts / label / f"run-{label}"
    folder.mkdir(parents=True)
    verdict = Verdict(passed=passed, reward=float(passed), summary="", winner=seat_of_winner)
    players = tuple(PlayerModel(m) for m in models)
    changes = {"run_id": folder.name, "model": label, "players": players, "verdict": verdict}
    write_json(folder / "rollout.json", make_record(task, has_replay=False, **changes))
    left_out(folder)
    return folder


def test_matches_are_counted_as_wins_and_never_as_solved_tasks(repo, capsys):
    file = tasks.find_task("count_together").directory / "task.toml"
    file.write_text(file.read_text("utf-8").replace("[agent]", "[agent]\nplayers = 2\ncompetitive = true"))
    match = tasks.find_task("count_together")
    post_match(match, ["a", "b"], 0)
    post_match(match, ["b", "a"], None)
    post_match(match, ["a", "a"], None, passed=False)
    assert failures() == []
    assert run_command("catalog")
    assert capsys.readouterr().out.splitlines() == [
        "| Model | Harness | count_up | Total |",
        "|---|---|---|---|",
        f"| {MODEL} | claude-agent-sdk | 1/1 | 1/1 |",
        "",
        "| Match | Model | Harness | Seat | Wins | Losses | Draws | Not finished |",
        "|---|---|---|---|---|---|---|---|",
        "| count_together | a | claude-agent-sdk | player 1 | 1 | 0 | 0 | 1 |",
        "| count_together | a | claude-agent-sdk | player 2 | 0 | 0 | 1 | 1 |",
        "| count_together | b | claude-agent-sdk | player 1 | 0 | 0 | 1 | 0 |",
        "| count_together | b | claude-agent-sdk | player 2 | 0 | 1 | 0 | 0 |",
    ]


def test_a_record_must_name_its_seats_and_a_real_winner(repo):
    match = dataclasses.replace(repo.task, players=2, competitive=True)
    folder = post_match(match, ["a", "b"], 2)
    names = [c.name for c in rollouts.check_rollout(folder, match) if not c.passed]
    assert names == ["winner is a player"]
    swapped = dataclasses.replace(rollouts.load_record(folder), players=(PlayerModel("b"), PlayerModel("a")))
    write_json(folder / "rollout.json", swapped)
    names = [c.name for c in rollouts.check_rollout(folder, match) if not c.passed]
    assert names == ["players match the folder", "winner is a player"]


def test_a_missing_library_is_explained(repo):
    file = repo.environment / "environment.toml"
    file.write_text(file.read_text("utf-8").replace("cge_test_counter:", "cge_test_not_built:"), "utf-8")
    [check] = probe_environment(repo.environment)
    assert not check.passed
    assert "someone/counter cannot be loaded here" in check.detail
    [failed] = [c for _, checks in rollouts.validate() for c in checks if not c.passed]
    assert "README.md says how" in failed.detail


def test_every_mode_of_an_environment_is_probed(repo):
    file = repo.environment / "environment.toml"
    file.write_text(
        file.read_text("utf-8")
        + '[[probe]]\nname = "from two"\noptions = {start = 2}\nactions = [{name = "add"}]\n',
        "utf-8",
    )
    checks = probe_environment(repo.environment)
    assert [c.name for c in checks][2:] == [f"from two: {c.name}" for c in checks[:2]]
    assert all(c.passed for c in checks)


def test_a_game_that_cannot_run_here_is_one_line_and_not_a_broken_rollout(repo, monkeypatch, capsys):
    def unavailable(directory):
        raise UnavailableError("the library is not there")

    monkeypatch.setattr(rollouts, "load_environment", unavailable)
    assert not run_command("validate"), "a check that did not happen is not a pass"
    said = capsys.readouterr().out
    assert "1 checked, 0 failed. 0 replays were played again" in said
    assert "\n1 replays of counter were not played back" in said
    assert "library" not in said
    run_command("validate", "--all")
    assert "the library is not there" in capsys.readouterr().out


def test_a_lost_game_cannot_be_posted_as_a_pass(repo):
    write_json(repo.rollout / "replay.json", play(repo.game, ["add"]))
    assert failures() == ["verdict agrees with the replay"]
    lost = Verdict(passed=False, reward=0.0, summary="counted to one")
    write_json(repo.rollout / "rollout.json", make_record(repo.task, verdict=lost))
    assert failures() == []


@pytest.mark.parametrize(
    ("outcome", "winner", "fits"),
    [
        (Status.WON, 0, True),
        (Status.LOST, 1, True),
        (Status.PLAYING, None, True),
        (Status.PLAYING, 0, True),
        (Status.PLAYING, 1, True),
        (Status.LOST, 0, False),
        (Status.WON, 1, False),
        (Status.WON, None, False),
    ],
)
def test_the_winner_of_a_match_is_the_one_in_the_replay(repo, outcome, winner, fits):
    replay = dataclasses.replace(play(repo.game, ["add"]), outcome=outcome)
    verdict = Verdict(passed=True, reward=1.0, summary="", winner=winner)
    assert rollouts.check_outcome(replay, verdict, competitive=True).passed is fits
