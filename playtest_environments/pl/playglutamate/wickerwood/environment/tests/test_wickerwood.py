import gzip
import itertools
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "baselines"))

import wickerwood.__main__ as command  # noqa: E402
from players import PLAYERS, search_player  # noqa: E402
from wickerwood.cards import CARDS, CHARMS, DEEP, EARLY, ELITE, FOES, LATE, SEASONS  # noqa: E402
from wickerwood.engine import FLOORS, HAND, MAX_HAND, Fight, FoeState, Game  # noqa: E402
from wickerwood.env import Wickerwood  # noqa: E402
from wickerwood.text import card_words, describe, foe_move_words  # noqa: E402
from wickerwood.walk import film_of, pack, played  # noqa: E402
from wickerwood.walk import walk as make_walk  # noqa: E402

from core.probes import probe_environment  # noqa: E402
from interfaces import Action, Replay, ReplayStep, Status  # noqa: E402


def walk(seed, player="random"):
    """Every position of one run, each a copy."""
    game, rng = Game(seed), random.Random(seed)
    yield game.copy()
    while game.options():
        game.pick(PLAYERS[player](game, rng))
        yield game.copy()


def fight(hand, *, foes=("bogling",), season="spring", draw=(), **changes):
    """A fight set up by hand, with foes of 50 bark."""
    game = Game(1)
    game.floor, game.phase = 1, "fight"
    game.fight = Fight(
        "fight",
        [FoeState(kind, 50, 50, 0) for kind in foes],
        list(draw),
        hand=list(hand),
        turn=1,
        season=SEASONS.index(season),
        sap=3,
    )
    for name, value in changes.items():
        setattr(game.fight, name, value)
    return game


def test_it_is_deterministic_and_resumes():
    checks = probe_environment(HERE.parent)
    assert all(check.passed for check in checks), checks


def test_runs_end_and_every_position_holds_together():
    for seed in range(40):
        for player in ("random", "greedy"):
            for game in walk(seed, player):
                assert 0 <= game.bark <= game.max_bark and game.acorns >= 0
                assert (game.phase == "fight") == (game.fight is not None)
                if game.fight:
                    cards = [*game.fight.hand, *game.fight.draw, *game.fight.spent, *game.fight.gone]
                    assert sorted(c for c in cards if c != "mud") == sorted(game.bundle)
                    assert len(game.fight.hand) <= MAX_HAND and game.fight.sap >= 0
                    assert game.fight.living()
            assert game.phase in ("won", "lost") and not game.options()


def test_a_saved_game_goes_on_in_the_same_way():
    for seed in range(5):
        positions = list(walk(seed, "greedy"))
        for game in positions[:: max(1, len(positions) // 12)]:
            saved = json.loads(json.dumps(game.to_json()))
            again = Game.from_json(saved)
            assert again.to_json() == saved
            for one in (game, again):
                rng = random.Random(0)
                while options := one.options():
                    one.pick(rng.choice(options))
            assert game.to_json() == again.to_json()


def test_nothing_that_can_be_seen_gives_the_hidden_order_away():
    """The same position with other cards on top and other luck to come must look the same, word for word."""
    looked = 0
    for seed in range(6):
        for game in walk(seed, "greedy"):
            other = game.imagine(seed + 99)
            assert describe(other) == describe(game)
            assert other.options() == game.options()
            looked += bool(game.fight and game.fight.draw != other.fight.draw)
    assert looked > 100, "the hidden order did differ"


def test_a_refused_pick_says_nothing_and_changes_nothing():
    for swap in (False, True):
        game = Wickerwood()
        game.step(Action("pick", args={"number": 1}))
        if swap:
            game.game = game.game.imagine(5)
        before = game.state()
        for number in (0, -1, 99, None, "1", 1.0, True):
            result = game.step(Action("pick", args={"number": number}))
            assert not result.changed and result.message == f"There is no option {number!r}."
        assert game.state() == before
    with pytest.raises(ValueError):
        game.step(Action("peek"))


def test_the_search_player_does_not_peek():
    for game in list(walk(3, "greedy"))[:40]:
        if game.fight and len(game.options()) > 1:
            other = game.copy()
            other.fight.draw.reverse()
            assert search_player(game, random.Random(1), 2) == search_player(other, random.Random(1), 2)


def test_every_position_can_be_put_in_words():
    phases = set()
    for seed in range(30):
        for player in ("random", "greedy"):
            for game in walk(seed, player):
                phases.add(game.phase)
                text = describe(game)
                assert f"{len(game.options())}. " in text or game.phase in ("won", "lost")
                assert str(game.seed) not in text or game.seed < 100
    assert phases >= {"map", "fight", "reward", "rest", "graft", "market", "lost"}
    assert all(card_words(key) for key in CARDS)
    assert all(foe_move_words(move) for foe in FOES.values() for move in foe.plan)


def test_every_foe_and_card_is_used():
    met = {kind for groups in (EARLY, LATE, DEEP, ELITE) for group in groups for kind in group} | {"feller"}
    assert met == set(FOES)
    for key, card in CARDS.items():
        if key == "mud":
            continue
        assert bool(card.season) == bool(card.bloom)
        aimed = {"hit", "burrs", "brittle", "chill", "hit_with_guard", "pull_burrs"}
        assert card.aimed == any(effect[0] in aimed for effect in (*card.does, *card.bloom)), key


@pytest.mark.parametrize(("season", "lost"), [("winter", 13), ("spring", 8)])
def test_a_card_blooms_in_its_own_season(season, lost):
    game = fight(["icicle"], season=season)
    assert ("[BLOOMS NOW]" in describe(game)) == (season == "winter")
    game.pick(("play", 0, 0))
    assert game.fight.foes[0].bark == 50 - lost


def test_hits_add_vigour_then_damp_then_brittle_then_guard():
    game = fight(["twig_jab"], vigour=2, damp=1)
    game.fight.foes[0].brittle, game.fight.foes[0].guard = 1, 4
    game.pick(("play", 0, 0))
    # 6 + 2 = 8, three quarters is 6, half as much again is 9, and 4 are stopped.
    assert game.fight.foes[0].bark == 45


def test_the_shown_blow_is_the_blow_that_lands():
    game = fight([], guard=3, cracked=1)
    game.fight.foes[0].vigour = 1
    assert "hit you for 12" in describe(game)
    game.pick(("end",))
    assert game.bark == 60 - 9
    assert game.fight.cracked == 0


def test_cracked_and_damp_last_as_long_as_they_say():
    game = fight([], foes=("gloomcap",))
    game.pick(("end",))
    assert game.fight.damp == 2
    game.pick(("end",))
    assert game.fight.damp == 1
    game = fight([], foes=("fog_weasel",))
    game.pick(("end",))
    assert game.fight.cracked == 2
    game.pick(("end",))
    assert (game.fight.cracked, game.bark) == (1, 60 - 18)


def test_burrs_thorns_and_roots():
    game = fight([], thorns=2, roots=3)
    game.fight.foes[0].burrs = 4
    game.pick(("end",))
    assert game.fight.foes[0].bark == 50 - 2 - 4
    assert (game.fight.foes[0].burrs, game.fight.guard, game.fight.thorns) == (3, 3, 0)


def test_a_fallen_foe_is_not_hit_again_and_the_last_one_ends_the_fight():
    game = fight(["leafstorm", "twig_jab"], foes=("ember_vole", "ember_vole"))
    game.fight.foes[0].bark = 2
    game.pick(("play", 0, 0))
    assert [foe.bark for foe in game.fight.foes] == [0, 50]
    game.fight.foes[1].bark = 1
    game.pick(("play", 0, 1))
    assert game.phase == "reward" and len(game.offer) == 3


def test_the_draw_takes_the_put_aside_cards_when_it_runs_out():
    game = fight(["twig_jab"], draw=["bark_up"], spent=["nest", "husk"])
    game.pick(("end",))
    assert sorted(game.fight.hand) == ["bark_up", "husk", "nest", "twig_jab"]
    assert len(game.fight.hand) < HAND


def test_night_ends_every_fight():
    game = fight([], foes=("gloomcap",))
    game.bark = game.max_bark = 2000
    turns = 0
    while game.phase == "fight":
        game.pick(("end",))
        turns += 1
    assert game.phase == "lost" and turns < 80


def test_every_place_on_the_map_can_be_reached_and_left():
    for seed in range(50):
        wood = Game(seed).map
        assert len(wood) == FLOORS
        for here, following in itertools.pairwise(wood):
            assert {n for place in here for n in place["to"]} == set(range(len(following)))


def test_charms_are_all_there_and_never_twice():
    for seed in range(30):
        for game in walk(seed, "greedy"):
            assert len(set(game.charms)) == len(game.charms) and set(game.charms) <= set(CHARMS)


def test_skill_shows():
    """A small sample of what `baselines/README.md` reports, on seeds that nothing was tuned on."""

    def floors(player, seeds):
        return sum(list(walk(seed, player))[-1].floors_cleared for seed in seeds) / len(seeds)

    seeds = range(2001, 2031)
    assert floors("random", seeds) + 3 < floors("greedy", seeds)
    assert floors("greedy", seeds[:8]) + 3 < floors("search", seeds[:8])


def test_the_port_starts_the_page_with_the_seed_only_if_one_is_given(monkeypatch, tmp_path):
    monkeypatch.setattr(command, "WEB", tmp_path)
    with pytest.raises(SystemExit, match="no page yet"):
        command.main(["--port", "8000"])
    (tmp_path / "server.py").write_text("", encoding="utf-8")
    served = []
    page = SimpleNamespace(serve=lambda port, seed: served.append((port, seed)))
    monkeypatch.setattr(command.importlib, "import_module", lambda name: page)
    command.main(["--port", "8000"])
    command.main(["--port", "8001", "--seed", "7"])
    assert served == [(8000, None), (8001, 7)]


def test_a_film_shows_each_position_and_none_of_its_secrets():
    positions = list(walk(3, "greedy"))
    picks, before = [], positions[0]
    for after in positions[1:]:
        numbers = range(1, len(before.options()) + 1)
        picks.append(next(n for n in numbers if picked(before, n) == after.to_json()))
        before = after
    film = json.loads(gzip.decompress(pack(played(3, picks))))
    assert (film["schema"], film["result"], film["picks"]) == ("wickerwood-walk/1", "lost", picks)
    assert len(film["views"]) == len(picks) + 1 and film["views"][-1]["phase"] == "lost"
    assert set(film) == {"schema", "views", "picks", "result"}
    for shown, game in zip(film["views"], positions, strict=True):
        assert (shown["bark"], len(shown["options"])) == (game.bark, len(game.options()))
        assert not {"seed", "rolls"} & set(shown)
        if game.fight:
            assert [c for c, _ in shown["fight"]["draw"]] == sorted(
                set(game.fight.draw), key=lambda c: CARDS[c].name
            )


def picked(game, number):
    after = game.copy()
    after.pick(after.options()[number - 1])
    return after.to_json()


def test_a_film_from_a_replay_is_the_film_of_its_picks():
    env, steps = Wickerwood(), []
    start = env.reset(5)
    for number in (1, 1, 2, 1):
        action = Action("pick", args={"number": number})
        steps.append(ReplayStep(action, env.step(action).state))
    replay = Replay("playglutamate/wickerwood", "0.1.0", start, tuple(steps), env.status())
    assert film_of(json.loads(json.dumps(replay.to_json()))) == pack(played(5, [1, 1, 2, 1]))
    with pytest.raises(ValueError, match="not 1"):
        make_walk([Game(1)], [1])


def test_status_follows_the_game():
    env = Wickerwood()
    env.game.phase = "won"
    assert env.status() is Status.WON
