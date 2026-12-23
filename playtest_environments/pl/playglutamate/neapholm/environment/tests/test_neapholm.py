from __future__ import annotations

import io
import json
import sys
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest
from neapholm.__main__ import main
from neapholm.engine import (
    HEXES,
    NAMES,
    NEIGHBOURS,
    Built,
    Craft,
    Ground,
    Island,
    Job,
    Night,
    OrderError,
    Tile,
    flood,
    learn,
    make_island,
    name_of,
    order,
    step_to,
)
from neapholm.env import Neapholm
from neapholm.server import GameServer, ahead, loss, next_goal, rest
from neapholm.text import describe
from PIL import Image

from interfaces import Action, Status

MIDDLE = NAMES["E5"]


def flat(height=2, nights=((1, ""),), **stores) -> Island:
    tiles = {at: Tile(height, Ground.GRASS) for at in HEXES}
    tiles[MIDDLE] = Tile(height, Ground.GRASS, Built.HALL)
    return Island(tiles, tuple(Night(*n) for n in nights), **stores)


def put(island, name, **changes):
    at = NAMES[name]
    old = island.tiles[at]
    values = {"height": old.height, "ground": old.ground, "built": old.built, "salt": old.salt}
    island.tiles[at] = Tile(**(values | changes))


def test_names_cover_the_map_once():
    assert len(NAMES) == len(HEXES) == 61
    assert name_of((0, 0)) == "E5" and "A1" in NAMES and "I5" in NAMES and "A6" not in NAMES


@pytest.mark.parametrize("seed", range(12))
def test_every_seed_gives_a_fair_island(seed):
    island = make_island(seed)
    assert island.tiles == make_island(seed).tiles and island.nights == make_island(seed).nights
    assert island.tiles[MIDDLE].built is Built.HALL
    assert len(island.nights) == 24 and max(n.tide for n in island.nights) == 4


def test_a_ring_keeps_low_land_dry_until_it_has_a_gap():
    island = flat(height=1)
    for at in NEIGHBOURS[MIDDLE]:
        island.tiles[at] = Tile(3, Ground.GRASS, Built.DYKE)
    assert MIDDLE not in flood(island.tiles, 3)
    assert MIDDLE in flood(island.tiles, 4)
    put(island, "E4", height=2)
    assert MIDDLE in flood(island.tiles, 3)


def test_the_tide_takes_buildings_and_leaves_salt():
    island = flat(height=2, nights=((3, ""), (1, "")))
    put(island, "E6", built=Built.FIELD)
    order(island, Job.SLEEP)
    assert island.tiles[NAMES["E6"]] == Tile(2, Ground.GRASS, salt=3)
    assert island.hands == 0 and island.over


def test_a_gale_wears_only_dykes_with_water_to_windward():
    island = flat(height=1, nights=((2, "west"),))
    for at in NEIGHBOURS[MIDDLE]:
        island.tiles[at] = Tile(3, Ground.GRASS, Built.DYKE)
    order(island, Job.SLEEP)
    worn = {name_of(at) for at in NEIGHBOURS[MIDDLE] if island.tiles[at].height == 2}
    wanted = {
        name_of(at) for at in NEIGHBOURS[MIDDLE] if step_to(at, "west") not in {MIDDLE, *NEIGHBOURS[MIDDLE]}
    }
    assert worn == wanted and 0 < len(worn) < 6


def test_ships_bring_people_only_with_lamp_bed_and_food():
    def morning(**changes):
        stores = {"food": 20, "timber": 5, "stages": 6} | changes
        beds = stores.pop("beds", True)
        island = flat(**stores)
        put(island, "D4", built=Built.TOWER)
        if beds:
            put(island, "D5", built=Built.HOUSE)
        order(island, Job.SLEEP)
        return island.hands, island.ships

    assert morning() == (5, 2)
    assert morning(beds=False) == (3, 2)
    assert morning(timber=0) == (3, 0)
    assert morning(stages=2) == (3, 0)
    assert morning(food=4) == (4, 2)
    assert morning(food=2) == (2, 2)


def test_dry_shallows_become_land():
    island = flat(height=3)
    put(island, "E5", height=0, ground=Ground.SHALLOWS, built=Built.NOTHING)
    order(island, Job.SLEEP)
    assert island.tiles[MIDDLE] == Tile(0, Ground.GRASS, salt=2)


@pytest.mark.parametrize(
    ("job", "tile"),
    [("comb", "E6"), ("sleep", "E6"), ("sleep", "\ud800"), ("comb", 5),
     ("fell", "E6"), ("quarry", "E6"), ("house", "E6"), ("tower", "E6"), ("dyke", "E5"), ("field", "E5"),
     ("field", None), ("dance", "E6"), ("field", "Z9"), ("", None)],
)  # fmt: skip
def test_impossible_orders_change_nothing(job, tile):
    game = Neapholm()
    game.island = flat(timber=0, stone=0)
    before = game.state_hash()
    result = game.step(Action(job, args={} if tile is None else {"tile": tile}))
    assert not result.changed and result.message and game.state_hash() == before


def test_one_job_for_each_person():
    island = flat()
    for _ in range(3):
        order(island, Job.COMB)
    with pytest.raises(OrderError, match="idle"):
        order(island, Job.COMB)


def test_sleeping_through_loses():
    game = Neapholm()
    while game.status() is Status.PLAYING:
        game.step(Action("sleep"))
    assert game.status() is Status.LOST
    assert not game.step(Action("sleep")).changed
    assert "You lost" in describe(game.island)


def test_picture():
    with Image.open(io.BytesIO(Neapholm().render_png())) as image:
        assert image.size == (1200, 856)


@pytest.fixture
def url():
    server = GameServer(0, seed=6)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def ask(url, path, data=None, **headers):
    body = None if data is None else json.dumps(data).encode()
    with urllib.request.urlopen(urllib.request.Request(url + path, body, headers)) as reply:
        return json.load(reply)


def test_the_page_can_play_undo_and_restart(url):
    start = ask(url, "/api/view")
    assert start["seed"] == 6 and not start["can_undo"]
    assert not ask(url, "/api/order", {"name": "comb"})["frames"]
    night = ask(url, "/api/order", {"name": "sleep"})
    assert night["frames"] and night["view"]["state"]["night"] == 1
    ask(url, "/api/undo", {})
    assert ask(url, "/api/undo", {})["state"] == start["state"]
    assert ask(url, "/api/reset", {"seed": 7})["seed"] == 7


@pytest.mark.parametrize(
    ("path", "data", "headers", "code"),
    [
        ("/api/view", None, {"Origin": "http://elsewhere.example"}, 403),
        ("/api/view", None, {"Host": "elsewhere.example"}, 403),
        ("/../env.py", None, {}, 404),
        ("/api/order", [], {}, 400),
        ("/api/order", {"name": 3}, {}, 400),
        ("/api/reset", {"seed": -1}, {}, 400),
        ("/api/reset", {"seed": "1"}, {}, 400),
    ],
)
def test_the_server_refuses(url, path, data, headers, code):
    with pytest.raises(urllib.error.HTTPError) as error:
        ask(url, path, data, **headers)
    assert error.value.code == code


def test_the_page_says_what_sleeping_brings_and_why_nobody_comes():
    def told(beds=True, **changes):
        island = flat(**({"food": 20, "timber": 5, "stages": 3} | changes))
        put(island, "D4", built=Built.TOWER)
        if beds:
            put(island, "D5", built=Built.HOUSE)
        before = island.copy()
        text = ahead(island)
        assert island == before
        return text

    assert told() == "1 will come to stay."
    assert "2 of the 3 stages" in told(stages=2)
    assert "no timber" in told(timber=0)
    assert "every bed" in told(beds=False)
    assert "no food to spare" in told(food=3)
    assert told(food=2) == "1 will leave hungry."
    island = flat(nights=((2, ""),), food=20, timber=5, stages=4)
    for name in ("A4", "B4", "C4", "D4"):
        put(island, name, height=1)
    put(island, "D4", built=Built.TOWER)
    assert (
        ahead(island)
        == "The sea will take a stage of the lighthouse. Nobody new: the lighthouse will stand in water."
    )


def test_moves_print_only_the_state(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["neapholm", "--moves", "comb, field A1, sleep"])
    main()
    shown = capsys.readouterr()
    state = json.loads(shown.out)
    assert state["night"] == 1 and state["timber"] == 5
    assert "field A1" in shown.err


def test_the_page_always_has_a_next_goal():
    def goal(beds=False, nights=((1, ""),) * 9, **changes):
        island = flat(nights=nights, **({"food": 30, "timber": 5, "stages": 3} | changes))
        put(island, "D4", built=Built.TOWER)
        if beds:
            put(island, "D5", built=Built.HOUSE)
        return next_goal(island)

    one_more = "light the old lighthouse. One more stage for 1 timber and 2 stone, and ships come."
    assert goal(stages=2) == one_more
    assert "2 more stages, each for" in goal(stages=1)
    assert goal(stages=0, food=0).startswith("more food")
    offer = (Craft.DYKER, Craft.FARMER)
    assert goal(offer=offer, met=1).endswith("The other craft comes back later.")
    assert goal(offer=offer, met=3).endswith("You will do without the other one.")
    assert "there is none" in goal(timber=0) and "the last" in goal(timber=1)
    assert goal().startswith("a bed for the next settler")
    assert goal(beds=True).startswith("food for the next settler")
    assert goal(stages=1, nights=((1, ""), (3, ""))) == (
        "keep the tide of night 2 away from the hall at E5 and 1 more. A ring of dykes does it."
    )
    far = ((1, ""),) * 8 + ((3, ""),)
    grown = {"beds": True, "nights": far, "hands": 1, "food": 90}
    assert goal(**grown).startswith("food for the next settler")
    held = "keep all 25 fed and dry until night 9. With 32 it is an island they will sing about."
    assert goal(hands=25, food=900) == held
    assert goal(hands=40, food=900) == "keep all 40 fed and dry until night 9."


def with_masters(**changes):
    masters = (Craft.DYKER, Craft.FARMER, Craft.CARPENTER, Craft.FORESTER)
    stores = {"timber": 40, "food": 200, "stages": 3, "masters": masters}
    island = flat(nights=((1, ""),) * 20, **(stores | changes))
    put(island, "D4", built=Built.TOWER)
    return island


def sleep(island, nights):
    for _ in range(nights):
        order(island, Job.SLEEP)


def test_masters_come_three_times_and_bring_back_what_was_refused():
    island = with_masters()
    assert not island.offer
    sleep(island, 1)
    assert island.offer == (Craft.DYKER, Craft.FARMER)
    with pytest.raises(OrderError, match="dyker or farmer"):
        learn(island, Craft.CARPENTER)
    learn(island, Craft.FARMER)
    with pytest.raises(OrderError, match="No master"):
        learn(island, Craft.DYKER)
    sleep(island, 5)
    assert island.offer == (Craft.CARPENTER, Craft.FORESTER)
    learn(island, Craft.CARPENTER)
    sleep(island, 6)
    assert set(island.offer) == {Craft.DYKER, Craft.FORESTER}
    learn(island, Craft.DYKER)
    sleep(island, 7)
    assert not island.offer and island.met == 3 and len(island.known) == 3


def test_a_master_waits_and_needs_a_ship():
    dark = with_masters(timber=0)
    sleep(dark, 3)
    assert not dark.offer and dark.met == 0
    island = with_masters()
    sleep(island, 9)
    assert island.offer == (Craft.DYKER, Craft.FARMER) and island.met == 1
    learn(island, Craft.DYKER)
    sleep(island, 1)
    assert island.offer == (Craft.CARPENTER, Craft.FORESTER)


def test_what_the_crafts_do():
    island = flat(timber=9, food=20, known=tuple(Craft), hands=5, idle=5)
    put(island, "D5", built=Built.HOUSE)
    put(island, "D4", built=Built.FIELD)
    put(island, "E4", ground=Ground.WOOD)
    assert island.beds == 7
    order(island, Job.DYKE, NAMES["F4"])
    order(island, Job.FELL, NAMES["E4"])
    order(island, Job.COMB)
    assert island.tiles[NAMES["F4"]].height == 4 and island.timber == 9 + 6 + 2
    order(island, Job.SLEEP)
    assert island.food == 20 + 5 - 5


def test_a_dyke_never_passes_the_top():
    island = flat(height=5, known=(Craft.DYKER,))
    order(island, Job.DYKE, NAMES["F4"])
    assert island.tiles[NAMES["F4"]].height == 6
    with pytest.raises(OrderError, match="as high as it goes"):
        order(island, Job.DYKE, NAMES["F4"])


BAD_LESSONS = ({}, {"craft": "baker"}, {"craft": 5}, {"craft": ["dyker"]}, {"tile": "E5"})


@pytest.mark.parametrize("args", [*BAD_LESSONS, {"craft": "dyker", "tile": "E5"}])
def test_bad_lessons_change_nothing(args):
    game = Neapholm()
    game.island = with_masters(offer=(Craft.DYKER, Craft.FARMER))
    before = game.state_hash()
    assert not game.step(Action("learn", args=args)).changed and game.state_hash() == before
    assert game.step(Action("learn", args={"craft": "dyker"})).changed


def test_the_night_says_what_the_dykes_saved():
    island = flat(height=1, nights=((2, ""),))
    for at in NEIGHBOURS[MIDDLE]:
        island.tiles[at] = Tile(3, Ground.GRASS, Built.DYKE)
    order(island, Job.SLEEP)
    assert "The dykes kept the sea off the hall at E5." in island.news


@pytest.mark.parametrize("seed", range(12))
def test_one_job_lights_the_old_lighthouse(seed):
    island = make_island(seed)
    order(island, Job.TOWER, island.tower())
    order(island, Job.SLEEP)
    assert island.ships == 1 and island.offer


def test_rest_stops_before_trouble_and_at_a_master():
    quiet = flat(food=200, nights=((1, ""),) * 4 + ((3, ""),))
    assert rest(quiet) == 4 and quiet.night == 4 and quiet.hands == 3 and quiet.timber == 4 + 4 * 3
    assert rest(quiet) == 0
    hungry = flat(food=6, nights=((1, ""),) * 5)
    assert rest(hungry) == 2 and hungry.hands == 3
    visited = with_masters()
    assert rest(visited) == 1 and visited.offer and rest(visited) == 0


def test_the_page_can_rest_and_take_it_back(url):
    start = ask(url, "/api/view")
    assert start["rest"] == 0
    quiet = ask(url, "/api/rest", {})
    assert quiet["changed"] and quiet["view"]["state"]["night"] > 1
    assert ask(url, "/api/undo", {})["state"] == start["state"]


def test_the_page_points_out_to_sea_when_the_land_is_full():
    island = flat(height=1, nights=((1, ""),) * 3 + ((2, ""),) * 9, food=60, timber=9, stages=3)
    put(island, "E5", height=3)
    assert next_goal(island).startswith("more land. Raise dykes further out, even in the shallows")
    put(island, "D5", height=3)
    assert next_goal(island).startswith("a bed for the next settler")


def test_a_field_feeds_only_if_somebody_is_idle():
    def breakfast(idle, fields):
        island = flat(food=30, idle=idle)
        for name in ("D4", "D5", "E6")[:fields]:
            put(island, name, built=Built.FIELD)
        order(island, Job.SLEEP)
        return island.food - 30 + 3

    assert [breakfast(idle, 2) for idle in (0, 1, 2, 3)] == [0, 3, 6, 6]
    assert breakfast(3, 0) == 0


def at_day_twenty(**changes):
    island = flat(nights=((1, ""),) * 24, **({"food": 90, "timber": 70, "night": 19} | changes))
    for name in ("D4", "D5"):
        put(island, name, built=Built.HOUSE)
    return island


def test_the_great_ship_comes_to_the_beacon_ready_or_not():
    island = at_day_twenty()
    order(island, Job.BEACON)
    assert island.beacon and island.timber == 10 and island.idle == 2
    with pytest.raises(OrderError, match="ready"):
        order(island, Job.BEACON)
    order(island, Job.SLEEP)
    assert island.hands == island.beds == 7 and island.food == 90 + 12 - 7
    crowded = at_day_twenty(food=0, hands=7, idle=7)
    order(crowded, Job.BEACON)
    order(crowded, Job.SLEEP)
    assert crowded.hands == 7 and crowded.food == 12 - 7
    dark = at_day_twenty()
    order(dark, Job.SLEEP)
    assert dark.hands == 3


@pytest.mark.parametrize(
    ("changes", "why"),
    [
        ({"night": 18}, "day 20"),
        ({"night": 20}, "day 20"),
        ({"timber": 59}, "costs 60"),
        ({"idle": 0}, "idle"),
    ],
)
def test_when_the_beacon_cannot_be_lit(changes, why):
    with pytest.raises(OrderError, match=why):
        order(at_day_twenty(**changes), Job.BEACON)


@pytest.mark.parametrize("seed", range(6))
def test_gales_come_more_and_more_often(seed):
    gales = [bool(night.gale) for night in make_island(seed).nights]
    assert not any(gales[:6]) and all(gales[17:]) and sum(gales[6:11]) <= 2 and sum(gales[11:17]) == 3


def test_rest_stops_on_the_day_of_the_great_ship():
    island = at_day_twenty(night=17)
    assert rest(island) == 2 and island.night == 19
    assert rest(island) == 0
    order(island, Job.BEACON)
    assert rest(island) > 0


def test_the_words_name_the_fields_and_the_beacon():
    island = at_day_twenty()
    put(island, "E6", built=Built.FIELD)
    assert " 1 fields" in describe(island) and "The beacon is lit" not in describe(island)
    order(island, Job.BEACON)
    assert "The beacon is lit" in describe(island)


def test_a_second_floor_doubles_the_beds():
    island = flat(timber=30)
    put(island, "D5", built=Built.HOUSE)
    order(island, Job.HOUSE, NAMES["D5"])
    assert island.beds == 3 + 4 and island.timber == 10
    with pytest.raises(OrderError, match="not empty grass"):
        order(island, Job.HOUSE, NAMES["D5"])
    island.known = (Craft.CARPENTER,)
    assert island.beds == 3 + 8
    poor = flat(timber=19)
    put(poor, "D5", built=Built.HOUSE)
    with pytest.raises(OrderError, match="costs 20 timber"):
        order(poor, Job.HOUSE, NAMES["D5"])
    drowned = flat(timber=30, nights=((3, ""),))
    put(drowned, "D5", built=Built.BIG_HOUSE)
    order(drowned, Job.SLEEP)
    assert "the big house at D5" in " ".join(drowned.news)


def test_only_a_single_field_may_be_let_go():
    def warning(*fields):
        island = flat(height=2, nights=((1, ""), (3, "")), stages=0, food=90)
        put(island, "E5", height=3)
        for name in fields:
            put(island, name, built=Built.FIELD)
        return next_goal(island)

    assert "or let it go" in warning("D4")
    assert "A ring of dykes does it." in warning("D4", "D5")


def hungry_island(idle, fields, houses=0, **changes):
    island = flat(**({"food": 0, "hands": 3, "idle": idle, "timber": 5, "stages": 3} | changes))
    put(island, "D4", built=Built.TOWER)
    for name in ("C3", "C4", "C5")[:fields]:
        put(island, name, built=Built.FIELD)
    for name in ("D5", "E6")[:houses]:
        put(island, name, built=Built.HOUSE)
    return island


def test_the_hint_speaks_of_hunger_before_anything_else():
    def goal(idle, fields, **changes):
        return next_goal(hungry_island(idle, fields, **changes))

    assert goal(2, 1).startswith(
        "leave 1 idle for the fields, or 3 will leave hungry tonight. With the others: "
    )
    assert goal(1, 1).startswith("sleep now. Leave the last one who is idle to the fields, or 3 will")
    assert goal(2, 2, houses=2, hands=6).startswith(
        "sleep now. Leave the 2 who are idle to the fields, or 6 will"
    )
    assert goal(2, 0).startswith("more food today, or 3 will leave hungry tonight. A field costs 1 timber")
    assert goal(0, 1).endswith("for want of idle people in the fields. Undo a job.")
    assert goal(0, 0).startswith("3 will leave hungry tonight, whatever you do now. For the others: ")
    assert "hungry" not in goal(3, 1, food=30)


def test_sleep_asks_before_people_or_homes_are_lost(url):
    assert loss(hungry_island(0, 1)) == "3 will leave hungry."
    assert loss(hungry_island(1, 1)) == ""
    crowded = hungry_island(1, 0, food=30, hands=6)
    assert loss(crowded) == "3 will leave for want of a bed."
    drowned = hungry_island(3, 1, food=30, nights=((3, ""),) * 2)
    put(drowned, "E5", height=3)
    assert loss(drowned) == ""
    put(drowned, "D5", built=Built.HOUSE)
    assert "The sea will take" in loss(drowned) and "the house at D5" in loss(drowned)
    assert ask(url, "/api/view")["loss"] == ""


def test_the_morning_says_why_people_left_hungry(url):
    server = GameServer(0)
    server.game.island = hungry_island(1, 3, houses=1, hands=5)
    message = server.order({"name": "sleep"})["message"]
    server.server_close()
    assert message.endswith("2 left hungry. Nobody was idle to tend 2 of the 3 fields.")


def test_a_field_comes_before_a_bed_if_the_fields_feed_too_few():
    def goal(food):
        return next_goal(hungry_island(7, 2, houses=2, hands=7, food=food))

    assert goal(5).endswith(
        "With the others: another field. All of them together feed 6 of the 7 people. A field costs 1 timber."
    )
    assert "a bed for the next settler" in goal(30)


def test_the_hint_names_the_holes_in_a_ring():
    island = flat(height=1, nights=((1, ""), (3, "")), food=90, stages=3)
    ring = ("D4", "D5", "E4", "E6", "F4", "F5")
    for name in ring:
        put(island, name, built=Built.DYKE, height=3)
    assert "keep the tide" not in next_goal(island)
    put(island, "E4", built=Built.DYKE, height=2)
    put(island, "F5", built=Built.DYKE, height=1)
    assert next_goal(island).endswith("the hall at E5. The water comes in at F5 and E4.")
    put(island, "D4", built=Built.DYKE, height=2)
    assert next_goal(island).endswith("comes in at F5, D4 and E4.")
    for name in ring:
        put(island, name, height=1)
    assert next_goal(island).endswith("the hall at E5. A ring of dykes does it.")


def test_the_great_ship_comes_before_a_stage_of_the_lighthouse():
    island = at_day_twenty(stages=4, night=17)
    island.nights = tuple(
        replace(night, tide=2) if n >= 18 else night for n, night in enumerate(island.nights)
    )
    for at, tile in island.tiles.items():
        island.tiles[at] = replace(tile, height=2)
    put(island, "C3", built=Built.TOWER, height=1)
    put(island, "C4", built=Built.NOTHING, height=1)
    for name in ("B2", "A1"):
        put(island, name, height=1)
    assert next_goal(island).startswith("the great ship passes on night 20")
    put(island, "C4", built=Built.HOUSE, height=1)
    assert "keep the tide of night 19 away from the house at C4 and 1 more" in next_goal(island)
