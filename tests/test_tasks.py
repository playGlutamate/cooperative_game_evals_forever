import pytest

from core import tasks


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
    with pytest.raises(ValueError, match="matches 0"):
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
