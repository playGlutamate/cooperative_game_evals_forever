"""A web page that tells the player more than its picture: `window.playtester?.connect({...})`."""

import pytest

import playtester
from playtester.conformance import Mark, examine
from playtester.screen.devtools import find_browser
from playtester.settings import load_settings
from playtester.wire import Listener

pytestmark = pytest.mark.skipif(find_browser() is None, reason="no Chrome, Edge or Chromium was found")

PAGE = """<!doctype html><title>Hopper</title><canvas id="c" width="320" height="200"></canvas><script>
const pen = c.getContext("2d");
let x = 20, coins = 3, jumps = 0, shop = false;
addEventListener("keydown", (event) => { if (event.code === "Space") jumps++; });
function draw() {
  x = (x + 1) % 320;
  pen.fillStyle = "#123"; pen.fillRect(0, 0, 320, 200);
  pen.fillStyle = "#fc6"; pen.fillRect(x, 80 - jumps * 9, 20, 20);
  requestAnimationFrame(draw);
}
draw();
const leaf = { name: "leaf" }; leaf.self = leaf;
const shopping = [{ name: "buy", arguments: { type: "object", required: ["count"],
  properties: { count: { type: "integer", minimum: 1 } } }, do({ count }) {
    if (count > coins) throw playtester.refuse("You cannot pay for that.");
    coins -= count;
} }];
const playing = [
  { name: "hop", description: "Jump once", press: ["Space"], seconds: 0.2 },
  { name: "enter_shop", do() { shop = true; window.playtester.connect({ actions: shopping }); } },
  { name: "glide", async do() { await new Promise((go) => setTimeout(go, 1500)); jumps += 2; } },
  { name: "late", async do() {
    await new Promise((go) => setTimeout(go, 300));
    throw playtester.refuse("Too late.");
  } },
  { name: "broken", do() { undefined.x; } },
];
window.playtester?.connect({
  about: "Hop three times.",
  observe: () => ({ text: `Hops ${jumps}, coins ${coins}`, status: jumps >= 3 ? "won" : "playing" }),
  state: () => ({ x, SECRET }), actions: playing, controls: CONTROLS,
});
</script>"""
NAMES = ["hop", "enter_shop", "glide", "late", "broken"]


@pytest.fixture
def open_page(tmp_path):
    games = []

    def start(controls: str = "false", secret: str = "7", settings: str = ""):
        page = PAGE.replace("CONTROLS", controls).replace("SECRET", f"secret: {secret}")
        (tmp_path / "index.html").write_text(page, encoding="utf-8")
        text = f'[game]\nurl = "index.html"\n{settings}\n[screen]\nsize = "320x200"\n'
        (tmp_path / "playtester.toml").write_text(text, encoding="utf-8")
        games.append(playtester.open_game(tmp_path))
        return games[-1]

    yield start
    for game in games:
        game.close()


def test_a_page_says_what_it_is_and_plays_its_own_actions(open_page) -> None:
    game = open_page()
    assert game.info.name == "Hopper" and game.info.about.startswith("Hop three times.")
    assert [action.name for action in game.actions()] == NAMES
    seen = game.reset()
    assert seen.text.startswith("Hops 0, coins 3\n") and seen.state["secret"] == 7
    assert "TypeError" in game.act("broken").problems[0]
    for hops in (1, 2, 3):
        seen = game.act("hop", screenshot=True)
        assert seen.text.startswith(f"Hops {hops},")
    assert seen.status == "won" and seen.screenshot
    assert game.act("hop").error.startswith("The game has ended.")
    assert game.reset().status == "playing"


def test_other_actions_for_another_screen(open_page) -> None:
    game = open_page()
    seen = game.act("enter_shop")
    assert [action.name for action in seen.actions] == ["buy"]
    assert game.act("buy", {"count": 5}).error == "You cannot pay for that."
    assert "coins 1" in game.act("buy", {"count": 2}).text
    assert "not possible now" in game.act("hop").error
    game.reset()
    assert [action.name for action in game.actions()] == NAMES


def test_the_usual_controls_stay_unless_the_page_says_no(open_page) -> None:
    game = open_page(controls="true", secret="leaf", settings='name = "Frog"')
    names = [action.name for action in game.actions()]
    assert game.info.name == "Frog" and {"press", "click", "hop"} <= set(names)
    seen = game.act("press", {"keys": ["space"]})
    assert seen.text.startswith("Hops 1") and "secret" not in (seen.state or {})
    assert "playtester: state cannot be shown" in seen.problems[0]


def test_an_adapter_without_a_mistake(open_page, tmp_path) -> None:
    open_page().close()
    findings = [one for one in examine(load_settings(tmp_path)) if one.mark is Mark.WRONG]
    assert findings == []


def test_an_action_that_waits_for_a_timer_gets_the_time_it_needs(open_page) -> None:
    game = open_page()
    game.reset()
    seen = game.act("glide")
    assert seen.text.startswith("Hops 2") and 1.5 <= seen.time <= 2
    assert game.act("late").events == ("Too late.",)


def test_a_game_in_a_page_within_the_page_speaks_for_itself(open_page, tmp_path) -> None:
    open_page().close()
    (tmp_path / "game.html").write_bytes((tmp_path / "index.html").read_bytes())
    frame = "<title>The portal</title><iframe src='game.html' width='320' height='200'></iframe>"
    (tmp_path / "index.html").write_text(frame, encoding="utf-8")
    with playtester.open_game(tmp_path) as game:
        assert game.info.about.startswith("Hop three times.")
        assert game.act("glide").text.startswith("Hops 2")


def test_a_slow_start_is_not_turned_away(open_page, monkeypatch) -> None:
    """A browser on a busy machine needs longer than a connection may stay silent."""
    monkeypatch.setattr("playtester.games.Listener", lambda seconds: Listener(0.05))
    assert open_page().observe().ok
