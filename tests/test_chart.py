from xml.etree import ElementTree

import pytest

from core.chart import draw
from core.rollouts import load_catalog


def test_the_chart_is_valid_and_names_every_task():
    catalog = load_catalog()
    words = {e.text for e in ElementTree.fromstring(draw(catalog, ["claude-opus-5-6"])).iter()}
    assert {t.path.name for t in catalog.tasks} <= words


def test_it_draws_at_most_three_models():
    with pytest.raises(ValueError, match="1 to 3"):
        draw(load_catalog(), ["a", "b", "c", "d"])
