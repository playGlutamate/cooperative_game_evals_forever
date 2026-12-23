import json
import random
import subprocess
import sys
import time

import pytest
from dendrology_battle import view
from dendrology_battle.cartridge import CHOICES, ROM, Cartridge
from dendrology_battle.emulator import Key
from dendrology_battle.env import BUTTONS, DendrologyBattle

from interfaces.environment import Action, Status

MOST_ACTIONS = 600


def press(*names):
    return [Action(name) for name in names]


def choose(choice):
    return Action("choose", 1, {"choice": choice})


def play_out(game, seed, rng):
    """Random but legal play to the end. Returns every action and the state after it."""
    game.reset(seed)
    history = []
    for _ in range(MOST_ACTIONS):
        if game.status() is not Status.PLAYING:
            return history
        options = press(*BUTTONS, "a", "a", "a")
        if game.versus:
            options += [choose(choice) for choice in CHOICES]
        action = rng.choice(options)
        history.append((action, game.step(action).state))
    raise AssertionError("the battle never ended")


@pytest.fixture(params=[False, True], ids=["solo", "versus"])
def game(request):
    return DendrologyBattle(versus=request.param)


@pytest.fixture
def versus():
    return DendrologyBattle(versus=True)


def test_the_same_actions_give_the_same_battle(game):
    history = play_out(game, 3, random.Random(3))
    picture = game.picture()
    game.reset(3)
    assert [game.step(action).state for action, _ in history] == [state for _, state in history]
    assert game.picture() == picture


def test_seeds_give_different_battles():
    game = DendrologyBattle()
    ends = set()
    for seed in range(4):
        game.reset(seed)
        while game.status() is Status.PLAYING:
            game.step(Action("a"))
        ends.add(json.dumps(game.view()))
    assert len(ends) > 1


def test_a_state_resumes_exactly(game):
    history = play_out(game, 5, random.Random(5))
    copy = DendrologyBattle()
    for (_, state), (action, after) in zip(history[:-1:9], history[1::9], strict=False):
        copy.reset()
        copy.load_state(json.loads(json.dumps(state)))
        assert copy.state() == state
        assert copy.step(action).state == after
    copy.load_state(game.state())
    assert (copy.picture(), copy.status()) == (game.picture(), game.status())


@pytest.mark.parametrize("change", [{"rom": "0"}, {"log": "Q"}, {"log": "3"}, {"log": "AA"}])
def test_a_state_that_does_not_fit_is_refused(change):
    game = DendrologyBattle()
    with pytest.raises(ValueError):
        DendrologyBattle().load_state({**game.state(), **change})


def test_nothing_happens_after_the_end():
    game = DendrologyBattle()
    while game.status() is Status.PLAYING:
        game.step(Action("a"))
    state, picture = game.state(), game.picture()
    assert not game.step(Action("a")).changed
    assert (game.state(), game.picture()) == (state, picture)


def test_the_view_follows_the_menus():
    game = DendrologyBattle()
    assert game.view()["menu"] == {"name": "commands", "cursor": "MOVE"}
    assert game.view()["ginkgo"]["announces"]["kind"] in view.INTENTS.values()
    assert game.step(Action("left")).state["view"]["menu"]["cursor"] == "ROOT"
    for action in press("right", "a"):
        game.step(action)
    seen = game.view()
    assert seen["menu"] == {"name": "moves", "cursor": "Scrape"}
    assert seen["ginkgo"]["projected_loss"] > 0
    assert [move["name"] for move in seen["moves"]] == ["Scrape", "Pine Needle", "Pinecone", "Pine Sap"]
    game.step(Action("b"))
    assert game.view()["menu"]["name"] == "commands"


@pytest.mark.parametrize(
    "action", [Action("jump"), Action("a", 1), choose(1), Action("choose", 0, {"choice": 1})]
)
def test_bad_actions_are_refused(action):
    with pytest.raises(ValueError):
        DendrologyBattle().step(action)


@pytest.mark.parametrize("choice", [0, 6, "1", True, None])
def test_bad_choices_are_refused(versus, choice):
    with pytest.raises(ValueError):
        versus.step(choose(choice))


def test_versus_takes_the_choices_in_either_order(versus):
    ends = []
    for actions in ([*press("a", "a"), choose(1)], [choose(1), *press("a", "a")]):
        versus.reset(9)
        for action in actions:
            versus.step(action)
        ends.append(versus.view())
    assert ends[0]["turn"] == 1
    assert ends[0]["pine"]["vigor"] < ends[0]["pine"]["max_vigor"]
    assert ends[0] == ends[1]


def test_the_ginkgo_chooses_once_and_only_what_it_can_pay(versus):
    assert versus.player_view(1)["your_choice_is_needed"]
    assert not versus.step(choose(4)).changed  # three drops of sap, and it has one
    assert versus.player_view(1)["your_choice_is_needed"]
    assert versus.step(choose(1)).message == ""
    assert not versus.player_view(1)["your_choice_is_needed"]
    log = versus.state()["log"]
    assert versus.step(choose(2)).message
    assert versus.state()["log"] == log


def test_neither_side_learns_of_the_others_choice(versus):
    before = [versus.player_view(player) for player in (0, 1)]
    picture = versus.picture()
    versus.step(choose(1))
    assert versus.player_view(0) == before[0]
    versus.reset()
    for action in press("a", "down", "up", "b", "left", "a"):
        versus.step(action)
        assert versus.player_view(1) == before[1]
    versus.reset()
    assert versus.picture() == picture


def test_the_rom_does_not_show_that_the_ginkgo_has_chosen():
    """Frame by frame, picture, sound and state are the same either way, but for the one flag."""

    def watch(*, choice):
        cartridge = Cartridge(ROM.read_bytes())
        cartridge.switch_on(versus=True)
        seen = []
        for _ in range(1200):
            block = cartridge.block()
            if choice and view.awaits_ginkgo(block) and not cartridge.answer_pending():
                cartridge.answer(choice)
            cartridge.emulator.set_keys(Key.DOWN if len(seen) % 50 > 45 else Key.NONE)
            cartridge.emulator.run()
            menu = view.phase(cartridge.block()) in view.MENUS
            if menu or seen:
                seen.append(
                    (cartridge.emulator.picture(), cartridge.emulator.sound(), cartridge.block()[:0x106])
                )
        return seen

    without, chosen = watch(choice=0), watch(choice=1)
    assert len(without) > 100
    assert without == chosen


def test_player_views_hold_no_secrets(versus):
    for player in (0, 1):
        text = json.dumps(versus.player_view(player))
        for word in ("announces", "seed", "log", "rng", "0x"):
            assert word not in text
    assert "menu" not in versus.player_view(1)
    assert "your_choice_is_needed" not in versus.player_view(0)


def test_headless_play_is_fast():
    game = DendrologyBattle()
    frames = 0

    def count(_):
        nonlocal frames
        frames += 1

    game.on_frame = count
    start = time.perf_counter()
    while game.status() is Status.PLAYING:
        game.step(Action("a"))
    speed = frames / (time.perf_counter() - start)
    print(f"{speed:.0f} drawn frames per second")
    assert speed > 600  # ten times as fast as the console


def test_command_line(tmp_path):
    def run(*args, **options):
        command = [sys.executable, ROM.parent.parent / "play.py", *args]
        return subprocess.run(command, capture_output=True, text=True, timeout=60, cwd=tmp_path, **options)

    assert json.loads(run("--moves", "A" * 200).stdout)["status"] == "lost"
    listed = run("--moves", "-", input='["a", {"name": "down", "player": 0}]')
    assert json.loads(listed.stdout)["menu"] == {"name": "moves", "cursor": "Pine Needle"}
    assert run("--moves", "Q").returncode == 2
    assert json.loads(run("--versus", "--moves", "5AA").stdout)["turn"] == 1
