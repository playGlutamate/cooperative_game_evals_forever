import argparse
import re
from urllib.parse import unquote

import pytest
from PIL import Image

from core import scaffold, site
from core.errors import UsageError
from tests.test_gallery import BOARD


def links(folder):
    page = (folder / "index.html").read_text(encoding="utf-8")
    return page, re.findall(r'(?:href|src)="([^"#]+)"', page)


def test_every_link_of_the_page_is_a_file_beside_it(repo, tmp_path):
    folder = tmp_path / "site"
    count = site.write(folder)
    page, found = links(folder)
    inside = [link for link in found if not link.startswith(site.REPOSITORY)]
    assert len(inside) > 5
    for link in inside:
        assert not link.startswith("/"), f"{link} would only work at the top of a site"
        assert (folder / unquote(link)).is_file(), link
    assert count == sum(file.is_file() for file in folder.rglob("*"))
    assert "Counter" in page and "claude-test-1 passed" in page
    assert site.WATCH in page and "in your browser" not in page, "nothing can be played on this one"


def test_a_published_page_has_no_button_that_needs_a_server(repo, tmp_path):
    settings = repo.environment / "environment.toml"
    settings.write_text(settings.read_text("utf-8") + 'controls = ["keyboard"]\n', "utf-8")
    (repo.environment / "play.py").write_text("", encoding="utf-8")
    site.write(tmp_path / "site")
    page, _ = links(tmp_path / "site")
    assert "data-game" not in page
    assert "Play it on your own machine." in page and "core.cli play counter" in page


def test_a_link_to_an_attempt_previews_its_card_once_the_address_is_known(repo, tmp_path):
    site.write(tmp_path / "plain")
    site.write(tmp_path / "public", "https://example.org/games/")
    [plain], [public] = ((tmp_path / name / "replays").glob("*.html") for name in ("plain", "public"))
    assert "og:image" not in plain.read_text(encoding="utf-8")
    [image] = re.findall(r'property="og:image" content="([^"]+)"', public.read_text(encoding="utf-8"))
    assert image.startswith("https://example.org/games/cards/")
    card = tmp_path / "public" / image.removeprefix("https://example.org/games/")
    assert card.read_bytes().startswith(b"\x89PNG")


def test_nothing_is_ever_overwritten(repo, tmp_path):
    (tmp_path / "mine.txt").write_text("mine", encoding="utf-8")
    for place in (tmp_path, tmp_path / "mine.txt"):
        with pytest.raises(UsageError, match="not an empty folder"):
            site.write(place)
    assert [file.name for file in tmp_path.glob("*.txt")] == ["mine.txt"]


@pytest.mark.parametrize(
    "address", ["javascript:alert(1)", 'https://a.b/"><script>', "example.org", "https://a.b/?x"]
)
def test_only_a_web_address_is_accepted(address):
    with pytest.raises(argparse.ArgumentTypeError):
        site._address(address)


def test_a_game_that_runs_in_the_browser_can_be_played_from_the_page(repo, tmp_path, monkeypatch):
    def write(folder):
        (folder / "counter").mkdir(parents=True)
        (folder / "counter" / "index.html").write_text("a game", encoding="utf-8")
        return {"counter": "counter/index.html"}

    monkeypatch.setattr(site.browser, "write", write)
    count = site.write(tmp_path / "site", games=True)
    page, found = links(tmp_path / "site")
    assert "play/counter/index.html" in found
    assert "Play it on your own machine." not in page
    assert count == sum(file.is_file() for file in (tmp_path / "site").rglob("*"))


def test_the_front_page_says_who_we_are_and_leads_with_games_to_play(repo, tmp_path, monkeypatch):
    scaffold.create("someone/aardvark")  # before "counter" in every order but this one
    monkeypatch.setattr(site.browser, "write", lambda folder: {"counter": "counter/index.html"})
    site.write(tmp_path / "site", "https://example.org/games", games=True)
    page, found = links(tmp_path / "site")
    head, body = page.split("</head>")
    assert site.NAME in head and site.NAME in body and "Pick a game" not in page
    assert 'property="og:image" content="https://example.org/games/social_card.png"' in head
    assert page.count(site.PLAY) == 3, "the description, the preview and the page"
    assert {"logo.svg"} <= set(found) and (tmp_path / "site" / "social_card.png").is_file()
    order = [body.index(f"<strong>{name}</strong>") for name in ("Counter", "Aardvark", "Your game here")]
    assert order == sorted(order)
    assert "How agents did" in body and "Challenges" in body, "a promise only where there are attempts"


def test_a_visitor_gets_links_where_the_local_page_has_commands(repo, tmp_path, monkeypatch):
    level = repo.environment.parent / "community_levels" / "an" / "ann" / "one.txt"
    level.parent.mkdir(parents=True)
    level.write_text("", encoding="utf-8")
    monkeypatch.setattr(site.browser, "write", lambda folder: {"counter": "counter/index.html"})
    site.write(tmp_path / "site", games=True)
    page, found = links(tmp_path / "site")
    where = f"{site.REPOSITORY}/tree/main/playtest_environments/so/someone/counter/derived_tasks/count_up"
    assert f"{site.REPOSITORY}/tree/main/playtest_environments/so/someone/counter/community_levels" in found
    assert where in found and "Give it to a model" not in page
    [play] = set(re.findall(r'<a class="button play"[^>]*>', page))
    assert "target" not in play, "Back should lead to the gallery"


def test_a_record_leads_to_how_to_beat_it(repo, tmp_path):
    site.write(tmp_path / "without")
    assert 'href="#records"' not in links(tmp_path / "without")[0], "there is no such place on the page"
    (repo.task.path / "records").mkdir()
    (repo.task.path / "records" / "0050_ann.txt").write_text("", encoding="utf-8")
    (repo.task.path / "record.toml").write_text(BOARD, encoding="utf-8")
    site.write(tmp_path / "site")
    page, _ = links(tmp_path / "site")
    assert 'href="#records"' in page and 'id="records"' in page and "core.cli record" not in page
    assert '/derived_tasks/count_up/README.md#beat-the-record"' in page


def test_previews_state_the_true_size_of_their_picture():
    with Image.open(site.MEDIA / "social_card.png") as card:
        assert card.size == site.SOCIAL_SIZE
