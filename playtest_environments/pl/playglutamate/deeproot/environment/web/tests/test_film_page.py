import gzip
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parent.parent
MILESTONES = "wood workbench stone_tools first_night iron armour rootworld boss_down bloom".split()


def load_file(path):
    spec = importlib.util.spec_from_file_location(f"deeproot_web_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


def load(name):
    sys.path[:0] = [] if str(WEB) in sys.path else [str(WEB)]
    return load_file(WEB / f"{name}.py")


@pytest.fixture(scope="module")
def film():
    return load("synthetic_film").make_film(7)


def test_the_synthetic_film_follows_the_contract_and_says_what_it_is(film):
    assert film["schema"] == "deeproot-film/1"
    assert film["synthetic"] is True
    assert film["result"]["milestones"] == MILESTONES
    x, y, z = film["size"]
    assert sum(count for _, count in film["blocks"]) == x * y * z
    steps = [frame["step"] for frame in film["frames"]]
    assert steps == sorted(set(steps))
    for frame in film["frames"]:
        assert 0 <= frame["day"] < 1
        for bx, by, bz, block in frame["set"]:
            assert 0 <= bx < x and 0 <= by < y and 0 <= bz < z and 0 <= block < len(film["palette"])


def test_the_same_seed_gives_the_same_film(film):
    assert load("synthetic_film").make_film(7) == film


@pytest.mark.parametrize("pack", [bytes, gzip.compress])
def test_the_page_needs_no_other_file(film, pack):
    page = load("film_page").build_page(pack(json.dumps(film).encode()))
    assert not re.search(r"<script[^>]*\ssrc=|<link\b|https?://", page)
    # Those of the pages that show several runs.
    others = {"several.js", "learn.js", "crowd.js", "swarm.js", "ending.js", "firsts.js", "training.js"}
    assert page.count("<script>") == len({p.name for p in (WEB / "src").glob("*.js")} - others)
    assert "Content-Security-Policy" in page


def test_a_real_run_becomes_a_page():
    recorded = WEB.parent / "films" / "first_win.json"
    assert "synthetic" not in json.loads(recorded.read_bytes())
    page = load("film_page").build_page(recorded.read_bytes(), 'Played by "a bot" <b>')
    assert 'data-note="Played by &quot;a bot&quot; &lt;b&gt;"' in page


def test_a_page_never_hides_that_nobody_knows_who_played(tmp_path):
    film, page = WEB.parent / "films" / "first_win.json", tmp_path / "page.html"
    command = [sys.executable, str(WEB / "film_page.py"), str(film), str(page)]
    assert "--note" in subprocess.run(command, capture_output=True, text=True, check=True).stderr
    assert "It is not stated who played" in page.read_text()
    assert not subprocess.run(
        [*command, "--note", "A bot"], capture_output=True, text=True, check=True
    ).stderr


def learn_inputs(film):
    """A real run cut short, so that three different films of one world are at hand. Only for these tests."""
    whole = json.loads(json.dumps(film))
    whole.pop("synthetic", None)
    films = {}
    for name, count in (("zero", 40), ("hand", 50), ("trained", 60)):
        films[name] = json.dumps(whole | {"frames": whole["frames"][:count]}).encode()
    rows = [
        {"checkpoint": n, "stage": "fight", "minutes": n, "games": 4, "wins": n, "mean_milestones": 7.0}
        for n in range(3)
    ]
    bot = {"games": 4, "wins": 2, "mean_milestones": 7.0}
    names = load("learn_page").NAMES.values()
    comparison = {"curve": {"seeds": [5, 8], "bots": dict.fromkeys(names, bot)}}
    return films, {"curve_seeds": [5, 8], "rows": rows}, comparison


def facts(page):
    return json.loads(page.split('id="facts-data">', 1)[1].split("</script>", 1)[0])


def test_what_is_missing_from_the_learning_page_stays_empty(film):
    films, curve, comparison = learn_inputs(film)
    build = load("learn_page").build_learn_page
    page = build({"zero": films["zero"], "hand": films["hand"]})
    assert 'id="film-hand"' in page
    assert 'id="film-trained"' not in page
    assert (facts(page)["curve"], facts(page)["test"]) == (None, None)
    full = facts(build(films, curve, comparison, "a </script> note"))
    assert full["curve"]["hand"] == 2
    assert [row["wins"] for row in full["curve"]["rows"]] == [0, 1, 2]
    assert full["test"] is None
    assert full["note"] == "a </script> note"
    assert not re.search(r"<script[^>]*\ssrc=|<link\b", page)


def test_the_recorded_runs_become_one_page():
    page = load("learn_page").recorded_page()
    told = facts(page)
    assert (told["seed"], told["curve"]["shipped"]) == (4242, 15)
    assert page.count('id="film-') == 3


def test_the_learning_page_refuses_what_cannot_be_compared(film):
    films, curve, comparison = learn_inputs(film)
    build = load("learn_page").build_learn_page
    with pytest.raises(ValueError, match="synthetic"):
        build({"zero": json.dumps(film).encode()})
    other = json.dumps(json.loads(films["hand"]) | {"seed": 8}).encode()
    with pytest.raises(ValueError, match="same world"):
        build({"zero": films["zero"], "hand": other})
    comparison["curve"]["bots"][load("learn_page").NAMES["hand"]] = {
        "games": 60,
        "wins": 2,
        "mean_milestones": 7,
    }
    with pytest.raises(ValueError, match="another number of games"):
        build(films, curve, comparison)
    comparison["curve"]["seeds"] = [9, 12]
    assert facts(build(films, curve, comparison))["curve"]["hand"] is None


def names_in(source, table):
    body = source.split(f"const {table} = {{\n", 1)[1].split("\n};", 1)[0]
    return set(re.findall(r"(?:^|, )\s*(\w+): ", body, re.MULTILINE))


def test_every_name_in_the_game_has_a_look_of_its_own():
    """Unknown names still show something, but a new block, item or creature deserves a drawing."""
    game = WEB.parent / "deeproot"
    blocks = load_file(game / "blocks.py")
    art, actors = ((WEB / "src" / name).read_text() for name in ("art.js", "actors.js"))
    drawn = names_in(art, "BLOCKS")
    assert set(blocks.PALETTE) <= drawn
    made = {drop for block in blocks.BLOCKS if block.drop for drop in block.drop[:1]}
    items = made | set(blocks.RECIPES) | set(blocks.TOOLS) | set(blocks.WEAPONS) | set(blocks.ARMOUR)
    items |= set(blocks.FOOD) | set(blocks.PLACEABLE) | {"heartseed"}
    assert items <= names_in(art, "ITEMS") | drawn
    table = (game / "engine.py").read_text().split("KINDS: dict[str, Kind] = {", 1)[1].split("}", 1)[0]
    creatures = set(re.findall(r'"(\w+)": Kind', table))
    assert creatures
    assert creatures == names_in(actors, "CREATURES")


def test_other_files_are_refused():
    with pytest.raises(ValueError, match="not a Deeproot film"):
        load("film_page").build_page(b'{"schema": "cge-replay/1"}')


def test_the_words_of_the_reference_pair_are_explained():
    said = set(re.findall(r'return "(\w+)"', (WEB.parents[1] / "reference_bot" / "pair.py").read_text()))
    table = (WEB / "src" / "duo.js").read_text().split("const WORDS = {", 1)[1].split("};", 1)[0]
    assert {"mine", "yours", "now", "take"} <= said
    assert said | {"root"} == set(re.findall(r"(\w+): \"", table))


def test_the_learning_page_has_all_that_the_director_asks_of_a_clock():
    """`several.js` stands in for the timeline. What it lacks only shows once a browser opens the page."""
    code = {name: (WEB / "src" / f"{name}.js").read_text() for name in ("director", "player", "several")}
    asked = set(re.findall(r"\btimeline\.(\w+)", code["director"] + code["player"]))
    [given] = re.findall(r"this\.timeline = \{(.+)\};", code["several"])
    assert "frame" in asked
    assert asked <= set(re.findall(r"(\w+):", given))


def test_both_recorded_pairs_become_one_page():
    page = load("pair_page").recorded_page()
    told = json.loads(re.search(r'id="pairs">(.+?)</script>', page)[1])
    assert [(run["key"], run["status"]) for run in told["runs"]] == [("agreeing", "won"), ("knowing", "lost")]
    assert told["seed"] == 4242 and told["games"] == 200
    assert [kind["wins"] for kind in told["kinds"]] == [111, 61, 35, 0]


def test_the_pair_page_refuses_what_it_cannot_show_honestly(film):
    pair_page = load("pair_page")
    data = {key: value for key, value in film.items() if key != "synthetic"}
    films = dict.fromkeys(("agreeing", "knowing"), json.dumps(data).encode())
    rows = {key: {"games": 200, "wins": 1} for key in pair_page.KINDS}
    with pytest.raises(ValueError, match="two players"):
        pair_page.build_pair_page(films, {"seeds": [13000, 13199], "pairs": rows})
    with pytest.raises(ValueError, match="not from the worlds"):
        pair_page.build_pair_page(films, {"seeds": [0, 13199], "pairs": rows})
    rows["silent"] = {"games": 40, "wins": 1}
    with pytest.raises(ValueError, match="same number"):
        pair_page.build_pair_page(films, {"seeds": [13000, 13199], "pairs": rows})


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_words_say_what_the_keeper_does_and_no_more():
    """Each frame is an act, and an event if it has one."""
    script = (WEB / "src" / "deeds.js").read_text("utf-8")
    script += """
      const steps = (n, act) => Array.from({ length: n }, () => [act]);
      const told = [...steps(40, "mine"), ["mine", { kind: "break", block: "iron_ore" }],
        ...steps(40, "idle"), ...steps(200, "mine"), ["craft", { kind: "craft", item: "iron_pick" }],
        ...steps(20, "move"),
        ["attack", { kind: "kill", mob: "husk", by: "sun" }], ...steps(40, "move"), ...steps(3, "attack"),
        ["attack", { kind: "kill", mob: "husk" }]];
      const frames = told.map(([act, ...events]) => ({ player: { act }, events }));
      const never = { fight: [Infinity, Infinity], bloomFrame: Infinity };
      const deeds = deedsOf({ frames, count: frames.length, who: 0, ...never });
      console.log(JSON.stringify([10, 60, 150, 281, 292, 302, 346].map((f) => deeds[f])));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    # Digging that leads to nothing is only digging, and a husk that the sun burns was not fought.
    assert json.loads(done.stdout) == [
        *("Digs for iron ore", "Waits", "Digs", "Makes an iron pick", "Walks", "Walks"),
        "Fights a husk",
    ]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_a_bot_that_only_waits_is_told_in_a_moment():
    script = "".join((WEB / "src" / f"{name}.js").read_text("utf-8") for name in ("math", "director"))
    script = script.replace('"use strict";', "")
    script += """
      const at = (act, x, events = []) => ({ player: { act, pos: [x, 9, 9] }, events });
      const starving = { kind: "hurt", by: "hunger" }, struck = { kind: "hurt", by: "husk" };
      const wait = (by) => Array.from({ length: 900 }, (_, f) => at("idle", 40, f % 80 === 79 ? [by] : []));
      const walk = Array.from({ length: 40 }, (_, f) => at("move", f));
      const seconds = [starving, struck].map((by) => {
        const frames = [...walk, ...wait(by), ...walk], events = [], fight = [Infinity, Infinity];
        const film = { count: frames.length, frames, events, bloomFrame: Infinity, fight };
        const time = new Timeline(film, true);
        return time.second(940) - time.second(41);
      });
      console.log(JSON.stringify(seconds));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    starving, struck = json.loads(done.stdout)
    assert starving <= 3.01
    assert struck > 10, "whoever is attacked does not only wait"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_sick_ground_does_not_look_like_stone():
    """Players dug it for stone, and got dirt. Seen from above it is nearer to earth than to anything grey."""
    sources = "\n".join((WEB / "src" / name).read_text(encoding="utf-8") for name in ("math.js", "art.js"))
    script = f"""{sources}
    const mean = (name) => {{
      const sum = [0, 0, 0];
      for (let i = 0; i < TILE * TILE; i++) {{
        const [r, g, b] = PAINT[name](i % TILE, Math.floor(i / TILE));
        [r, g, b].forEach((v, k) => (sum[k] += v / TILE ** 2));
      }}
      return [name, sum];
    }};
    console.log(JSON.stringify(Object.fromEntries(["blight", "dirt", "stone", "cobble"].map(mean))));
    """
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    colour = json.loads(done.stdout)

    def far(a, b):
        return sum((p - q) ** 2 for p, q in zip(colour[a], colour[b], strict=True)) ** 0.5

    assert far("blight", "dirt") < far("blight", "stone") / 2
    assert far("blight", "dirt") < far("blight", "cobble") / 2
    assert max(colour["blight"]) - min(colour["blight"]) > 20, "grey reads as stone"
