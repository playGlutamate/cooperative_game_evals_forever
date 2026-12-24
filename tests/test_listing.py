"""`core.cli list` says only what the files say."""

import re
from dataclasses import replace

import pytest

from core.errors import UsageError
from core.listing import describe, facts
from core.rollouts import Catalog, PostedRollout, load_catalog
from core.tasks import REPO, benchmark_tasks


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


def entry(text, name):
    """The lines of one task, from its name to the empty line after it."""
    return text.split(f"\n  {name}", 1)[1].split("\n\n", 1)[0]


def one(catalog, name, **changes):
    """The catalog with one attempt at this task, a real record with these changes."""
    task = next(t for t in catalog.tasks if t.path.name == name)
    record = replace(catalog.rollouts[0].record, task=task.id, **changes)
    return Catalog(catalog.environments, catalog.tasks, (PostedRollout(record, task.path, current=True),))


def test_every_task_and_game_is_there(catalog):
    text = describe(catalog)
    assert all(f"\n  {t.path.name}" in text and t.title in text for t in catalog.tasks)
    assert all(e.title in text for e in catalog.environments)


def test_what_a_task_needs_comes_from_its_files(catalog):
    text = describe(catalog)
    assert "the model must see images" in entry(text, "play_visual")
    assert "the model can look at images" in entry(text, "patch_turbosmak\n")
    assert "images" not in entry(text, "through_the_wood")
    assert "4 players, as a team" in entry(text, "multi_agent_4p")
    assert "2 players, against each other" in entry(text, "head_to_head")
    assert "at most 20 min and 60 turns" in entry(text, "predict_the_board")


def test_a_task_that_nobody_tried_says_so_and_gives_no_time(catalog):
    shown = entry(describe(Catalog(catalog.environments, catalog.tasks, ())), "basic_play_test")
    assert "no model has posted an attempt" in shown
    assert "took" not in shown


def test_times_and_names_come_from_the_attempts(catalog):
    shown = entry(describe(one(catalog, "best_line", model="some-model", duration_sec=300.0)), "best_line")
    assert "posted attempts took 5 min" in shown
    assert "attempted by some-model" in shown
    short = entry(describe(one(catalog, "best_line", duration_sec=12.0)), "best_line")
    assert "took under a minute" in short


def test_an_outside_agent_is_named_with_its_harness_and_its_time_is_left_out(catalog):
    posted = one(catalog, "best_line", model="m", harness="outside-codex", players=(), duration_sec=300.0)
    shown = entry(describe(posted), "best_line")
    assert "attempted by m (outside-codex)" in shown
    assert "took" not in shown


def test_an_attempt_at_an_older_version_does_not_count(catalog):
    posted = one(catalog, "best_line")
    old = replace(posted, rollouts=(replace(posted.rollouts[0], current=False),))
    assert "only at an older one" in entry(describe(old), "best_line")


def test_only_one_game_or_one_list(catalog):
    assert describe(catalog, "starter").count("[good first task]") == 5
    text = describe(catalog, "deeproot")
    assert "where_was_this" in text  # in the game, though not in the benchmark of the same name
    assert "best_line" not in text
    with pytest.raises(UsageError, match="Did you mean wickerwood"):
        describe(catalog, "wickerwod")


def test_other_pages_get_the_same_facts_as_values(catalog):
    task = next(t for t in catalog.tasks if t.path.name == "head_to_head")
    known = facts(task, catalog)
    assert (known.limit_minutes, known.players, known.starter) == (60, 2, False)
    assert known.needs == ("2 players, against each other",)


def test_a_list_keeps_its_order_and_says_what_earns_a_part(catalog):
    text = describe(catalog, "ladder")
    steps = re.findall(r"^  (\d)\. (\w+)", text, re.M)
    assert [int(n) for n, _ in steps] == list(range(1, 8))
    assert (steps[0][1], steps[-1][1]) == ("safe_till_dawn", "build_the_bot")
    assert text.count("    score: ") == 7
    assert "score: " not in describe(catalog)
    assert "score: Floors cleared, out of 20" in describe(catalog, "wickerwood")


def test_the_page_about_models_names_the_real_limits(catalog):
    page = (REPO / "docs" / "models.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (\d) \| `(\w+)` \| (\d+) min, (\d+) turns \|", page, re.M)
    ladder = [t.path.name for t in benchmark_tasks("ladder")]
    assert [name for _, name, _, _ in rows] == ladder
    known = {t.path.name: t for t in catalog.tasks}
    for _, name, minutes, turns in rows:
        assert (int(minutes) * 60, int(turns)) == (known[name].agent_timeout_sec, known[name].max_turns)
