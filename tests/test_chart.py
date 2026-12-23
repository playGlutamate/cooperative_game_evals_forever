from xml.etree import ElementTree

import pytest

from core.chart import draw
from core.rollouts import load_catalog


def test_the_chart_is_valid_and_names_every_task_that_was_attempted():
    catalog = load_catalog()
    words = {e.text for e in ElementTree.fromstring(draw(catalog, ["claude-opus-5-6"])).iter()}
    tried = {r.record.task for r in catalog.rollouts if "claude-opus-5-6" in r.record.model}
    assert {t.path.name for t in catalog.tasks if t.id in tried} <= words
    waiting = {t.path.name for t in catalog.tasks if t.id not in tried}
    assert not waiting & words
    assert not waiting or any(str(len(waiting)) in w and "no attempt" in w for w in words if w)


def test_the_chart_says_at_which_effort_each_model_ran():
    catalog = load_catalog()
    ran_at = {r.record.effort for r in catalog.rollouts if r.record.model == "claude-opus-5-6"}
    words = [e.text or "" for e in ElementTree.fromstring(draw(catalog, ["claude-opus-5-6"])).iter()]
    [said] = [w for w in words if "Effort: Opus 5.6" in w]
    assert ran_at
    assert all(effort in said for effort in ran_at)


def test_it_draws_at_most_three_models():
    with pytest.raises(ValueError, match="1 to 3"):
        draw(load_catalog(), ["a", "b", "c", "d"])
