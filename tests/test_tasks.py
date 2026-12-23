import dataclasses

import pytest

from core import runner, tasks
from core.tasks import find_task
from interfaces import PlayerModel, Verdict


def edit(task, old, new):
    file = task.directory / "task.toml"
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new), encoding="utf-8")


def test_tasks_are_found_and_loaded(repo):
    assert [t.path.name for t in tasks.all_tasks()] == ["count_together", "count_up"]
    assert tasks.find_task("someone/counter/count_up") == repo.task
    assert repo.task.players == 1
    assert repo.task.instruction(0) == "You are player 1."
    assert repo.task.environment_version() == "1.0.0"
    with pytest.raises(ValueError, match="there is no task called"):
        tasks.find_task("up")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("cge-task/1", "cge-task/9", "schema"),
        ("someone/counter/count_up", "someone/counter/other", "folder says"),
        ('"session"', '"quiz"', "unknown kind"),
        ("interactive_rule_discovery", "mind_reading", "taxonomy"),
    ],
)
def test_bad_task_files_are_refused(repo, old, new, message):
    edit(repo.task, old, new)
    with pytest.raises(ValueError, match=message):
        tasks.load_task(repo.task.path)


def test_the_hash_covers_every_task_file_but_not_caches(repo):
    before = repo.task.hash()
    cache = repo.task.directory / "__pycache__"
    cache.mkdir()
    (cache / "a.pyc").write_bytes(b"x")
    assert repo.task.hash() == before
    (repo.task.directory / "instruction.md").write_text("Changed.", encoding="utf-8")
    assert repo.task.hash() != before


def test_one_model_means_everyone_and_a_match_names_both_sides(repo):
    solo, pair = repo.task, dataclasses.replace(repo.task, players=2)
    match = dataclasses.replace(pair, competitive=True)
    assert solo.lineup(["a"]) == (PlayerModel("a"),)
    assert pair.lineup(["a"], ["high"]) == (PlayerModel("a", "high"),) * 2
    assert pair.lineup(["a", "b"], ["high", "default"]) == (PlayerModel("a", "high"), PlayerModel("b"))
    assert (pair.matchup("aa"), pair.matchup("ab")) == ("a", "a_and_b")
    assert (match.matchup("aa"), match.matchup("ab"), match.matchup("ba")) == ("a_vs_a", "a_vs_b", "b_vs_a")


@pytest.mark.parametrize(
    ("models", "efforts"),
    [
        (["a", "b"], []),
        (["a"], ["low", "high"]),
        (["../a"], []),
        (["a/b"], []),
        ([".."], []),
        (["a_vs_b"], []),
        ([""], []),
    ],
)
def test_bad_lineups_are_refused(repo, models, efforts):
    with pytest.raises(ValueError):
        repo.task.lineup(models, efforts)


def test_a_competitive_task_says_so_and_needs_an_opponent(repo):
    assert not repo.task.competitive
    edit(repo.task, "[agent]", "[agent]\ncompetitive = true")
    with pytest.raises(ValueError, match="two players"):
        tasks.load_task(repo.task.path)
    edit(repo.task, "[agent]", "[agent]\nplayers = 2")
    assert tasks.load_task(repo.task.path).competitive


def test_what_a_grader_wants_shown_is_kept_with_the_attempt(monkeypatch, tmp_path):
    async def attempt(task, contestant, output):
        shown = output / "verdict" / "shown"
        shown.mkdir(parents=True)
        (output / "submission").mkdir()
        (shown / "answer.json").write_text("{}", encoding="utf-8")
        return runner.Result(runner.NO_ATTEMPT, Verdict(passed=False, reward=0.0, summary="nothing"))

    monkeypatch.setattr(runner, "attempt", attempt)
    task = find_task("basic_play_test")
    record, folder = runner.record_rollout(task, [PlayerModel("nobody")], tmp_path)
    assert (folder / "shown" / "answer.json").read_text(encoding="utf-8") == "{}"
    assert not record.has_replay


def test_the_taxonomy_is_in_alphabetical_order():
    """Two pull requests that each add a capability at the end of the list would always conflict."""
    assert list(tasks.capabilities()) == sorted(tasks.capabilities())
