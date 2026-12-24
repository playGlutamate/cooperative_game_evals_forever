import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest
from evercarrot import field as world
from evercarrot.env import CHEW, FULL, GROWN, MOUTH, SIZE, EvercarrotEnv, living, trained
from evercarrot.picture import carrot, error
from evercarrot.server import HOST, GameServer

from interfaces.environment import Action, Status


def hungry(env):
    """Bites where most cells live. Returns the bites it took."""
    rows, columns = np.mgrid[:SIZE, :SIZE]
    while env.status() is Status.PLAYING:
        solid = env.field[..., world.SOLID] > world.ALIVE
        best = max(
            (int(solid[(rows - y) ** 2 + (columns - x) ** 2 <= MOUTH**2].sum()), x, y)
            for x in range(SIZE)
            for y in range(SIZE)
        )
        env.step(Action("bite", args={"x": best[1], "y": best[2]}))
    return env.state()["bites"]


def test_one_cell_becomes_the_carrot_stays_and_heals():
    env = EvercarrotEnv()
    assert error(world.colours(world.one_cell())) > 0.05
    assert error(world.colours(env.field)) < 0.003
    env.step(Action("bite", args={"x": 9, "y": 8}))
    hurt = error(world.colours(env.field))
    for _ in range(20):
        env.step(Action("wait"))
    assert error(world.colours(env.field)) < hurt / 4


def test_it_can_be_eaten_up_by_a_quick_eater():
    env = EvercarrotEnv()
    assert 3 <= hungry(env) < FULL
    assert env.status() is Status.WON


def test_a_slow_eater_gets_full():
    env = EvercarrotEnv()
    for _ in range(FULL):
        env.step(Action("bite", args={"x": 12, "y": 12, "wait": 60}))
    assert env.status() is Status.LOST
    before = env.state()
    assert not env.step(Action("bite")).changed
    assert env.state() == before


def test_the_state_brings_everything_back():
    env = EvercarrotEnv()
    env.reset(5)
    env.step(Action("left"))
    env.step(Action("bite", args={"wait": 7}))
    env.step(Action("wait"))
    again = EvercarrotEnv()
    again.load_state(json.loads(json.dumps(env.state())))
    assert again.state() == env.state()
    assert np.array_equal(again.field, env.field)
    assert env.state()["steps"] == GROWN + 7 + 2 * CHEW


@pytest.mark.parametrize("args", [{"x": -1}, {"x": SIZE}, {"y": 1.5}, {"x": True}, {"wait": 201}, {"x": "3"}])
def test_strange_bites_are_refused(args):
    with pytest.raises(ValueError, match="whole number"):
        EvercarrotEnv().step(Action("bite", args=args))


def test_an_empty_field_stays_empty_and_numbers_never_run_away():
    nothing = np.zeros_like(world.one_cell())
    assert not world.grow(nothing, trained(), 1, 1).any()
    wild = world.net(np.full(world.NUMBERS, 1e6))
    field = world.one_cell()
    for step in range(30):
        field = world.grow(field, wild, 0, step)
    assert living(field) > 0
    assert np.abs(field).max() <= world.LIMIT


def test_about_half_of_the_cells_act_in_a_step():
    share = np.mean([world.chance(seed, step) for seed in range(5) for step in range(40)])
    assert 0.49 < share < 0.51


def test_the_wanted_picture_fits_into_the_field():
    solid = carrot()[..., 3]
    assert 120 < solid.sum() < 180
    assert not solid[[0, -1]].any()
    assert not solid[:, [0, -1]].any()


def test_the_page_gets_its_files_and_nobody_else_does():
    server = GameServer(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    home = f"http://{HOST}:{server.server_port}"
    try:
        for name in ("/", "/field.js", "/net.json"):
            with urllib.request.urlopen(home + name, timeout=10) as answer:
                assert answer.read()
        with pytest.raises(urllib.error.HTTPError, match="404"):
            urllib.request.urlopen(home + "/../evercarrot/env.py", timeout=10)
        with pytest.raises(urllib.error.HTTPError, match="403"):
            urllib.request.urlopen(urllib.request.Request(home, headers={"Host": "evil.example"}), timeout=10)
    finally:
        server.shutdown()
        server.server_close()
