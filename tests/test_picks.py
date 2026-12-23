import re

import pytest

from core import gallery, picks, site
from core.rollouts import load_catalog
from tests.conftest import RUN_ID

PICKS = f"""[[pick]]
run = "{RUN_ID}"
title = "Up & <up>"
words = "It counts to three."
step = 2

[[pick]]
run = "20260101T000000Z-nobody-posted-this"
title = "Not here"
words = "It is not posted."
step = 0
"""


@pytest.fixture
def picked(repo, tmp_path, monkeypatch):
    file = tmp_path / "picks.toml"
    file.write_text(PICKS, encoding="utf-8")
    monkeypatch.setattr(picks, "FILE", file)
    return repo


def test_only_posted_attempts_are_shown_and_the_page_says_that_they_were_picked(picked):
    page = gallery.Gallery().html()
    assert "Start with these" in page and "won or lost" in page
    assert "Up &amp; &lt;up&gt;" in page and "Not here" not in page
    assert page.index("Start with these") < page.index('class="game"')


def test_without_a_posted_pick_there_is_no_empty_row(repo):
    assert "Start with these" not in gallery.Gallery().html()


def test_the_site_has_the_picture_and_the_replay_of_a_pick(picked, tmp_path):
    site.write(tmp_path / "site")
    page = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    for link in (f"moments/{RUN_ID}.png", f"replays/{RUN_ID}.html"):
        assert f'"{link}"' in page and (tmp_path / "site" / link).is_file()


def test_our_picks_are_posted_and_short_and_have_the_picture_they_name():
    chosen, posted = picks.load(), {a.record.run_id: a for a in load_catalog().rollouts}
    assert [pick.run for pick in chosen] == list(picks.among(posted)), "each is posted, can be watched, once"
    for pick in chosen:
        assert posted[pick.run].current, f"{pick.run} is from an older version of its task"
        assert len(pick.words) <= 130 and re.fullmatch(r"[^.]+\.", pick.words), "one short sentence"
        assert gallery.kind_of(pick.picture(posted[pick.run])) == "image/png"
