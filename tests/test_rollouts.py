import argparse
import dataclasses
import json

import pytest

from core import rollouts
from interfaces import Status
from tests.conftest import MODEL, RUN_ID, make_record, play, write_json


def failures():
    return [check.name for _, checks in rollouts.validate() for check in checks if not check.passed]


def run_command(*words):
    parser = argparse.ArgumentParser()
    rollouts.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(words)
    return args.run(args)


def test_a_good_rollout_passes(repo, capsys):
    assert run_command("validate")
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
    later = dataclasses.replace(play(repo.game, []), initial_state={"count": 2})
    write_json(repo.rollout / "replay.json", later)
    assert failures() == []
    modified = dataclasses.replace(later, outcome=Status.WON, meta={"resimulate": False})
    write_json(repo.rollout / "replay.json", modified)
    assert run_command("validate")
    assert "SKIPPED" in capsys.readouterr().out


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
        "| Model | count_together | count_up | Total |",
        "|---|---|---|---|",
        f"| {MODEL} | - | 1/1 | 1/1 |",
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
