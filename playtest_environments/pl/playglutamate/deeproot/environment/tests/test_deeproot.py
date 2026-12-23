import json
import random
import subprocess
import sys
from pathlib import Path

import pytest
from deeproot.__main__ import play
from deeproot.blocks import AIR, BLOCKS, ID, LAYER, LETTERS, MILESTONES, PALETTE, RECIPES, ROW, SX, SY, SZ
from deeproot.engine import BLOOM_DAY, DAY_STEPS, GROW_STEPS, Boss, Game
from deeproot.env import DeeprootEnv
from deeproot.film import Recorder
from deeproot.worldgen import SEAL_HIGH, SEAL_LOW, generate

from interfaces.environment import Action, Status

ENVIRONMENT = Path(__file__).resolve().parent.parent
FILMS = ENVIRONMENT / "films"


def at(x, y, z):
    return x + ROW * z + LAYER * y


def flat_game(seed=5):
    """A player on an empty stone plain with no creatures, so that every number can be worked out by hand."""
    game = Game(seed)
    game.mobs.clear()
    for y in range(20, SY):
        game.blocks[LAYER * y : LAYER * (y + 1)] = bytes([ID["stone"] if y < 30 else AIR]) * LAYER
    p = game.players[0]
    p.x, p.y, p.z = 20, 30, 20
    return game, p


def test_letters_and_names_are_unique():
    assert len(set(PALETTE)) == len({b.letter for b in BLOCKS}) == len(BLOCKS)
    assert "?" not in {b.letter for b in BLOCKS}


def test_every_recipe_can_be_met():
    known = {b.drop[0] for b in BLOCKS if b.drop} | set(RECIPES) | {"meat"}
    assert all(name in known for r in RECIPES.values() for name, _ in r.needs)


@pytest.mark.parametrize("seed", range(12))
def test_every_world_can_be_finished(seed):
    world = generate(seed)
    count = world.blocks.count
    assert count(ID["log"]) + count(ID["pale_log"]) > 40
    assert count(ID["iron_ore"]) >= 25
    assert count(ID["coal_ore"]) >= 40
    x, y, z = world.spawn
    assert world.blocks[at(x, y, z)] == world.blocks[at(x, y + 1, z)] == AIR
    assert world.blocks[at(*world.sapling)] == ID["sapling"]
    # Nobody gets into the Rootworld without an iron pick.
    seal = world.blocks[LAYER * SEAL_LOW : LAYER * (SEAL_HIGH + 1)]
    assert set(seal) <= {ID["deeprock"], ID["root"]}
    # The living root leads from the sapling to the lair without a gap.
    root, seen, edge = (
        {ID["root"], ID["heartroot"]},
        set(),
        [at(x := world.sapling[0], y - 1, world.sapling[2])],
    )
    while edge:
        i = edge.pop()
        if i not in seen and 0 <= i < len(world.blocks) and world.blocks[i] in root:
            seen.add(i)
            edge += [i + s for s in (1, -1, ROW, -ROW, LAYER, -LAYER)]
    assert at(*world.lair) in seen


@pytest.mark.parametrize("seed", range(12))
def test_every_quarter_of_the_rootworld_has_a_gall(seed):
    world = generate(seed)
    assert world.blocks.count(ID["gall"]) == 4
    places = [(i % ROW, i // LAYER, i // ROW % SZ) for i in world.galls]
    assert {(x >= SX // 2, z >= SZ // 2) for x, _, z in places} == {(a, b) for a in (0, 1) for b in (0, 1)}
    assert all(world.blocks[at(x, y + 1, z)] == AIR or y < SEAL_LOW for x, y, z in places)


def test_the_worm_wakes_when_the_last_gall_is_cut_and_only_iron_hurts_it():
    game = Game(5)
    p = game.players[0]
    x, _, z = game.world.lair
    p.x, p.y, p.z = x + 5, 3, z
    p.worn = ["iron_helm", "iron_plate", "iron_boots"]
    for _ in range(8):
        game.step("wait")
    assert game.boss is None
    for i in game.world.galls:
        game._set(i, AIR)
    for _ in range(8):
        game.step("wait")
    head = next(m for m in game.mobs if m.kind == "gnaw")
    p.inventory["stone_sword"] = 1
    for sword, wounds in (("stone_sword", 0), ("iron_sword", 7)):
        p.inventory[sword] = 1
        p.x, p.y, p.z = head.x + 1, head.y, head.z
        p.ready, health = 0, head.health
        assert game._attack(p, {"id": head.id})
        assert health - head.health == wounds
    head.health = 1
    p.ready = 0
    game.boss.phase = "stunned"
    assert game._attack(p, {"id": head.id})
    assert p.inventory["heartseed"] == 1
    assert "boss_down" in game.latched
    assert not [m for m in game.mobs if m.kind.startswith("gnaw")]


def test_worlds_differ_by_seed():
    assert len({generate(seed).blocks for seed in range(6)}) == 6


def test_walking_climbs_one_block_but_not_two():
    game, p = flat_game()
    game.blocks[at(21, 30, 20)] = ID["stone"]
    game.blocks[at(22, 30, 20)] = game.blocks[at(22, 31, 20)] = game.blocks[at(22, 32, 20)] = ID["stone"]
    assert game.step("move", {"dir": "east"})
    assert (p.x, p.y) == (21, 31)
    assert not game.step("move", {"dir": "east"})
    assert (p.x, p.y) == (21, 31)


def test_long_falls_hurt():
    game, p = flat_game()
    p.y = 36
    for _ in range(8):
        game.step("wait")
    assert (p.y, p.health) == (30, 17)


def test_mining_needs_the_right_tool_and_an_open_side():
    game, p = flat_game()
    below = {"at": [20, 29, 20]}
    assert not game.step("mine", below)
    assert "needs a pick" in game.message
    p.inventory["wood_pick"] = 1
    assert not game.step("mine", {"at": [20, 28, 20]})
    assert "buried" in game.message
    for _ in range(4):
        assert game.step("mine", below)
    assert (p.inventory["stone"], p.y) == (1, 29)
    assert not game.step("mine", {"at": [26, 29, 20]})
    assert "out of reach" in game.message


def test_changing_the_target_starts_mining_again():
    game, p = flat_game()
    p.inventory["wood_pick"] = 1
    for spot in ([20, 29, 20], [21, 29, 20]) * 5:
        game.step("mine", {"at": spot})
    assert "stone" not in p.inventory


def test_a_player_can_climb_on_a_pillar():
    game, p = flat_game()
    p.inventory["dirt"] = 2
    for _ in range(2):
        assert game.step("place", {"at": [p.x, p.y, p.z], "block": "dirt"})
    assert p.y == 32
    assert "dirt" not in p.inventory


def test_blocks_float_nowhere_and_never_replace_others():
    game, p = flat_game()
    p.inventory["dirt"] = 1
    assert not game.step("place", {"at": [22, 32, 20]})
    assert not game.step("place", {"at": [21, 29, 20]})
    assert p.inventory == {"dirt": 1}


def test_crafting_uses_up_what_it_needs():
    game, p = flat_game()
    p.inventory.update(log=1)
    assert game.step("craft", {"item": "plank"})
    assert p.inventory == {"plank": 4}
    assert not game.step("craft", {"item": "wood_pick"})
    assert "workbench" in game.message
    game.blocks[at(23, 30, 20)] = ID["workbench"]
    assert game.step("craft", {"item": "wood_pick"})
    assert p.inventory == {"wood_pick": 1}


def test_milestones_count_only_in_order():
    game, p = flat_game()
    p.inventory.update(ingot=16, log=1)
    game.blocks[at(23, 30, 20)] = ID["workbench"]
    for item in ("iron_helm", "iron_plate", "iron_boots"):
        assert game.step("craft", {"item": item})
    assert game.latched == ["armour"]
    assert game.milestones == []
    for name in ("wood", "stone_tools", "workbench"):
        game._latch(name)
    assert game.milestones == ["wood", "workbench", "stone_tools"]


def test_the_first_dawn_is_a_milestone():
    game, p = flat_game()
    for name in MILESTONES[:3]:
        game._latch(name)
    for y in (30, 31):
        for x, z in ((19, 20), (21, 20), (20, 19), (20, 21)):
            game.blocks[at(x, y, z)] = ID["stone"]
    game.blocks[at(20, 32, 20)] = ID["stone"]
    kinds = []
    for _ in range(DAY_STEPS):
        game.step("wait")
        kinds += [e["kind"] for e in game.events if e["kind"] in {"dawn", "dusk"}]
    assert kinds == ["dusk", "dawn"]
    assert game.milestones[-1] == "first_night"
    assert p.health > 0


def test_husks_come_at_night_strike_and_can_be_killed():
    game, p = flat_game()
    game.step_count = DAY_STEPS // 2 + 1
    assert game.is_night
    game._add("husk", 24, 30, 20)
    while p.health == 20:
        game.step("wait")
    assert p.health == 17
    p.inventory["stone_sword"] = 1
    for _ in range(40):
        game.step("attack")
        if any(e["kind"] == "kill" for e in game.events):
            break
    assert any(e["kind"] == "kill" for e in game.events)


def test_the_rootworld_hurts_without_armour():
    game, p = flat_game()
    p.x, p.y, p.z = 4, 6, 4
    for up in (0, 1):
        game.blocks[at(4, 6 + up, 4)] = AIR
    game.blocks[at(4, 5, 4)] = ID["rootrock"]
    for _ in range(12):
        game.step("wait")
    assert p.health <= 18


def test_the_heartseed_makes_the_tree_bloom_and_wins():
    game, p = flat_game()
    x, y, z = game.world.sapling
    p.x, p.y, p.z = x + 2, y, z
    for up in (0, 1, 2):
        game.blocks[at(x + 2, y + up, z)] = AIR
    assert not game.step("plant")
    p.inventory["heartseed"] = 1
    for name in MILESTONES[:-1]:
        game._latch(name)
    assert game.step("plant")
    for _ in range(GROW_STEPS):
        game.step("wait")
    assert game.status == "won"
    assert game.milestones == list(MILESTONES)
    assert game.day == pytest.approx(BLOOM_DAY)
    assert game.blocks.count(ID["blossom"]) > 200


def test_bad_actions_are_refused():
    env = DeeprootEnv()
    for action in (
        Action("fly"),
        Action("move", 1),
        Action("move", args={"dir": "up"}),
        Action("mine", args={"at": [1, 2]}),
        Action("mine", args={"at": [1, 2, True]}),
        Action("craft", args={"item": "crown"}),
        Action("place", args={"block": "root"}),
        Action("attack", args={"id": "1"}),
        Action("eat", args={"item": ["berry"]}),
    ):
        with pytest.raises(ValueError):
            env.step(action)


def test_places_outside_the_world_are_only_out_of_reach():
    env = DeeprootEnv()
    for spot in ([-1, 30, 5], [5, 99, 5], [10**9, 0, 0]):
        assert not env.step(Action("mine", args={"at": spot})).changed


def random_actions(seed, count):
    rng = random.Random(seed)
    for _ in range(count):
        name = rng.choice(["move", "move", "mine", "mine", "attack", "place", "craft", "eat", "wait"])
        yield Action(
            name, 0, {"dir": rng.choice(["north", "south", "east", "west"])} if name == "move" else {}
        )


def test_a_saved_state_goes_through_json_and_resumes():
    env, copy = DeeprootEnv(), DeeprootEnv()
    env.reset(4)
    for number, action in enumerate(random_actions(1, 1500)):
        if number % 100 == 0:
            copy.load_state(json.loads(json.dumps(env.state())))
        env.step(action)
        copy.step(action)
        assert copy.game.players == env.game.players
    assert copy.state_hash() == env.state_hash()
    assert copy.game.blocks == env.game.blocks


def test_an_observation_shows_the_blocks_around_and_no_secrets():
    env = DeeprootEnv()
    env.reset(3)
    seen = env.observe()
    (x0, y0, z0), (wide, high, deep) = seen["blocks"]["origin"], seen["blocks"]["size"]
    cells = seen["blocks"]["cells"]
    assert len(cells) == wide * high * deep
    for x, y, z in ((x0, y0, z0), (x0 + 3, y0 + 2, z0 + 9), (x0 + wide - 1, y0 + high - 1, z0 + deep - 1)):
        i = (x - x0) + wide * ((z - z0) + deep * (y - y0))
        assert cells[i] == chr(LETTERS[env.game.blocks[at(x, y, z)]])
    assert not {"seed", "lair", "rng", "latched"} & set(seen)


def test_a_picture_can_be_drawn():
    env = DeeprootEnv()
    before = env.state_hash()
    assert env.render_png().startswith(b"\x89PNG")
    assert env.state_hash() == before


def check_film(film):
    """The contract that the film player relies on."""
    assert film["schema"] == "deeproot-film/1"
    assert film["size"] == [SX, SY, SZ]
    assert sum(count for _, count in film["blocks"]) == SX * SY * SZ
    assert [f["step"] for f in film["frames"]] == list(range(film["result"]["steps"] + 1))
    assert film["frames"][0]["inventory"] == {}


def test_a_film_rebuilds_the_final_world():
    game = Game(6)
    recorder = Recorder(game)
    for action in random_actions(2, 600):
        game.step(action.name, action.args)
        recorder.frame()
        if game.status != "playing":
            break
    film = json.loads(json.dumps(recorder.film()))
    check_film(film)
    blocks = [block for block, count in film["blocks"] for _ in range(count)]
    for frame in film["frames"]:
        for x, y, z, block in frame.get("set", ()):
            blocks[at(x, y, z)] = block
    assert bytes(blocks) == bytes(game.blocks)


@pytest.mark.parametrize(
    "path", sorted(p for p in FILMS.glob("*.json") if ".actions" not in p.name), ids=lambda p: p.name
)
def test_the_shipped_films_are_real(path):
    """Playing the recorded actions again gives the very same film."""
    film = json.loads(path.read_text())
    check_film(film)
    _, recorder = play(film["seed"], json.loads(path.with_suffix(".actions.json").read_text()))
    assert json.loads(json.dumps(recorder.film())) == film


def test_command_line(tmp_path):
    film, png = tmp_path / "film.json", tmp_path / "end.png"
    command = [
        sys.executable,
        ENVIRONMENT / "play.py",
        "replay",
        "-",
        "--seed",
        "3",
        "--film",
        film,
        "--png",
        png,
    ]
    done = subprocess.run(
        command, input='[{"name": "wait"}]', capture_output=True, text=True, timeout=60, cwd=tmp_path
    )
    assert json.loads(done.stdout)["step"] == 1
    check_film(json.loads(film.read_text()))
    assert png.read_bytes().startswith(b"\x89PNG")


def test_playing_on_after_the_end_changes_nothing():
    env = DeeprootEnv()
    env.game.status = "lost"
    before = env.state()
    assert env.step(Action("move")).status is Status.LOST
    assert env.state() == before


def pair_at_the_root():
    """Two armed players on solid ground beside a heartroot, and the worm lying still between them."""
    game = Game(5, players=2)
    game.mobs.clear()
    for y in range(3, 12):
        game.blocks[LAYER * y : LAYER * (y + 1)] = bytes([ID["rootrock"] if y == 3 else AIR]) * LAYER
    game.blocks[at(20, 5, 20)] = ID["heartroot"]
    for p, x in zip(game.players, (21, 25), strict=True):
        p.x, p.y, p.z = x, 4, 20
        p.worn = ["iron_helm", "iron_plate", "iron_boots"]
        p.inventory["iron_sword"] = 1
    head = game._add("gnaw", 24, 4, 20)
    game.boss = Boss("stunned", 10**6, (24, 4, 20), [(24, 4, 20)])
    return game, head


def test_the_shell_opens_only_to_the_partner_of_the_one_who_holds():
    game, head = pair_at_the_root()
    game.step("wait", {}, 0)
    assert game.step("attack", {"id": head.id}, 1)
    assert "closed" in game.message
    assert head.health == 200
    for _ in range(4):
        game.step("hold", {}, 0)
        game.step("attack", {"id": head.id}, 1)
    assert head.health < 200


def test_nobody_opens_the_shell_for_their_own_sword():
    game, head = pair_at_the_root()
    p = game.players[0]
    head.x = 22
    game.boss.trail = [(22, 4, 20)]
    for _ in range(12):
        game.step("hold", {}, 0)
        game.step("wait", {}, 1)
        p.ready = 0
        game.step("attack", {"id": head.id}, 0)
        assert "closed" in game.message
        game.step("wait", {}, 1)
    assert head.health == 200


def test_hands_slip_and_must_rest_until_the_strain_is_gone():
    game, _ = pair_at_the_root()
    held = 0
    while game.step("hold", {}, 0):
        held += 1
        game.step("wait", {}, 1)
    assert held == 30
    game.step("wait", {}, 1)
    rested = 0
    while game.players[0].slipped:
        assert not game.step("hold", {}, 0)
        game.step("wait", {}, 1)
        rested += 1
    assert 25 <= rested <= 31


def test_two_who_hold_at_once_are_both_thrown_off():
    game, _head = pair_at_the_root()
    game.players[1].x = 22
    game.step("hold", {}, 0)
    assert not game.step("hold", {}, 1)
    assert [p.slipped for p in game.players] == [True, True]
    assert not game.shell_open
    assert sum(e["kind"] == "grip_lost" for e in game.events) == 2


def test_words_reach_the_partner_and_nothing_else_does():
    game, _ = pair_at_the_root()
    game.step("wait", {"say": "now"}, 0)
    seen = game.observe(1)["partners"][0]
    assert seen["said"] == "now"
    assert set(seen) == {"pos", "health", "act", "said"}
    for words in (5, "x" * 61, ["now"]):
        with pytest.raises(ValueError):
            game.step("wait", {"say": words}, 1)


def test_a_game_for_two_is_saved_and_resumes():
    game, _ = pair_at_the_root()
    game.step("hold", {"say": "mine"}, 0)
    copy = Game.from_json(json.loads(json.dumps(game.to_json())))
    assert copy.players == game.players


def test_alone_there_is_no_hold_and_no_talk():
    game, _ = flat_game()
    with pytest.raises(ValueError):
        game.step("hold")
    assert not {"partners", "strain", "player"} & set(game.observe())


def test_a_film_of_two_shows_both():
    game, _ = pair_at_the_root()
    recorder = Recorder(game)
    game.step("hold", {"say": "mine"}, 0)
    game.step("wait", {}, 1)
    recorder.frame()
    frame = recorder.film()["frames"][-1]
    assert [p["act"] for p in frame["players"]] == ["hold", "idle"]
    assert frame["players"][0] == frame["player"] | {"said": "mine", "target": [20, 5, 20]}
    assert "said" not in frame["players"][1]
    assert recorder.film()["player_count"] == 2
    assert frame["shell"] == "open"
    assert {"kind": "say", "text": "mine", "player": 0} in frame["events"]
