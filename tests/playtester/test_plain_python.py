"""Ordinary Python, played without an adapter: classes, objects, modules, Gymnasium."""

import enum
import textwrap
from dataclasses import dataclass
from typing import Literal

import pytest

import playtester
from playtester.conformance import Mark, examine
from playtester.errors import PlaytesterError
from playtester.settings import read_settings


class Fruit(enum.Enum):
    APPLE = 1
    PEAR = 2


class SoldOut(Exception):
    """The game's own word for no."""


class Market:
    """Sell fruit until you have five coins."""

    def __init__(self, seed: int = 0) -> None:
        self.coins = 0
        self.seed = seed
        self._stock = {Fruit.APPLE: 3, Fruit.PEAR: 1}

    def sell(self, fruit: Fruit, price: int = 1) -> None:
        """Sell one piece.

        Not shown to a player.
        """
        if price > 3:
            raise ValueError("Nobody pays that much.")
        if not self._stock[fruit]:
            raise SoldOut("There are no more of these.")
        self._stock[fruit] -= 1
        self.coins += price
        print(f"Somebody bought it for {price}.")

    def shout(self, words: str, how: Literal["loud", "soft"] = "loud") -> str:
        return f"{words}!" if how == "loud" else words

    def broken(self) -> None:
        """Has a bug."""
        int("five")

    def link(self, other: "Market") -> None:
        """No player can give another market."""

    def get_stock(self) -> dict:
        return self._stock

    def _hidden(self) -> None:
        pass

    @property
    def won(self) -> bool:
        return self.coins >= 5

    def __str__(self) -> str:
        return f"{self.coins} coins"


def test_a_class_without_an_adapter() -> None:
    with playtester.open_game(Market) as game:
        assert game.info.name == "Market" and game.info.about == "Sell fruit until you have five coins."
        actions = {action.name: action for action in game.actions()}
        assert set(actions) == {"sell", "shout", "broken"}
        assert actions["sell"].description == "Sell one piece."
        assert actions["sell"].arguments == {
            "type": "object",
            "properties": {
                "fruit": {"type": "string", "enum": ["APPLE", "PEAR"]},
                "price": {"type": "integer"},
            },
            "required": ["fruit"],
        }
        assert game.reset(seed=4).state["seed"] == 4
        seen = game.act("sell", {"fruit": "APPLE", "price": 3})
        assert (seen.text, seen.events, seen.status) == ("3 coins", ("Somebody bought it for 3.",), "playing")
        assert game.act("sell", {"fruit": "PEAR", "price": 9}).error == "Nobody pays that much."
        assert game.act("shout", {"words": "Pears"}).events == ("Pears!",)
        assert "ValueError: invalid literal" in game.act("broken").problems[0]
        assert game.act("sell", {"fruit": "PEAR"}).status == "playing"
        assert game.act("sell", {"fruit": "PEAR"}).error == "There are no more of these."
        assert game.act("sell", {"fruit": "APPLE"}).status == "won"
        assert game.reset().text == "0 coins"


@dataclass
class Counter:
    count: int = 0

    def add(self, number: int) -> bool:
        self.count += number
        return number > 0

    def is_over(self) -> bool:
        return self.count > 3


def test_an_object_begins_again_as_it_was() -> None:
    with playtester.open_game(Counter(count=2)) as game:
        assert game.act("add", {"number": 0}).events == ("add: False",)
        assert game.act("add", {"number": 2}).status == "over"
        assert game.reset().text == "Counter(count=2)"


class Nim:
    """Take the last match."""

    players = ("Ann", "Bob")

    def __init__(self) -> None:
        self.matches, self.turn, self.winner = 5, "Ann", None

    def take(self, number: Literal[1, 2], player: str) -> None:
        if player != self.turn:
            raise ValueError("Wait for your turn.")
        self.matches -= number
        if self.matches <= 0:
            self.winner = player
        self.turn = "Bob" if player == "Ann" else "Ann"

    def view(self, player: str) -> str:
        return f"{player} sees {self.matches} matches"


def test_two_players_who_take_turns() -> None:
    with playtester.open_game(Nim) as game:
        assert game.info.players == ("Ann", "Bob")
        assert game.reset().turn == ("Ann",)
        assert game.act("take", {"number": 1}, player="Bob").error == "Wait for your turn."
        assert game.act("take", {"number": 2}, player="Ann").text == "Ann sees 3 matches"
        game.act("take", {"number": 1}, player="Bob")
        assert game.act("take", {"number": 2}, player="Ann").status == "won"
        assert game.observe(player="Bob").status == "lost"


def test_a_module_and_the_settings(tmp_path) -> None:
    (tmp_path / "plain_module_game.py").write_text(
        textwrap.dedent('''
            """A lamp."""
            from random import randint
            lit = False
            def switch():
                """Turn it on or off."""
                global lit
                lit = not lit
            def show():
                print("The lamp is", "on." if lit else "off.")
        ''')
    )
    settings = read_settings('[game]\npython = "plain_module_game"', tmp_path / "playtester.toml")
    with playtester.open_game(settings) as game:
        assert [action.name for action in game.actions()] == ["switch"]
        assert game.act("switch").text == "The lamp is on."
        assert game.reset().text == "The lamp is off."
    assert {finding.mark for finding in examine(settings)} <= {Mark.OK, Mark.NOTE}


def test_an_error_in_the_class_shows_only_its_own_lines() -> None:
    class Leaky:
        def __init__(self) -> None:
            raise KeyError("no plank")

        def row(self) -> None:
            pass

    with pytest.raises(PlaytesterError) as error:
        playtester.open_game(Leaky)
    text = str(error.value)
    assert "KeyError: 'no plank'" in text and text.count("File ") == 1 and __file__ in text


def test_something_that_is_no_game_says_what_to_do() -> None:
    with pytest.raises(PlaytesterError, match="no method that a player could use") as error:
        playtester.open_game(object())
    assert "`actions`, `act` and `observe`" in error.value.fix


@pytest.mark.parametrize(
    ("name", "options", "action", "arguments", "text"),
    [
        ("CartPole-v1", {}, "step", {"action": 1}, "Observation: ["),
        ("FrozenLake-v1", {"render_mode": "ansi"}, "step", {"action": 2}, "SFFF"),
        ("MountainCarContinuous-v0", {}, "step", {"action": [0.5]}, "Reward so far: -0.0"),
    ],
)
def test_a_gymnasium_environment(name: str, options: dict, action: str, arguments: dict, text: str) -> None:
    gymnasium = pytest.importorskip("gymnasium")
    with playtester.open_game(gymnasium.make(name, **options)) as game:
        first = game.reset(seed=3)
        assert text in game.act(action, arguments).text
        assert game.reset(seed=3) == first
        wrong = game.act(
            action, {"action": 99 if action == "step" and name != "MountainCarContinuous-v0" else [7]}
        )
        assert not wrong.ok


@pytest.mark.parametrize(
    ("code", "found"),
    [
        (
            """
            class Card:
                def flip(self): pass
            class Deck:
                def __init__(self, cards): self.cards = cards
                def draw(self): pass
                def __str__(self): return ""
            class Patience:
                def move(self, pile: int): pass
                def __str__(self): return "A K Q"
                @property
                def won(self): return False
            """,
            "patience:Patience",
        ),
        ("class Tool:\n    def run(self): pass\n    def __str__(self): return ''", None),
        ("def broken(:", None),
    ],
)
def test_init_finds_the_class(tmp_path, code: str, found: str | None) -> None:
    from playtester.engines import engines, find_games

    (tmp_path / "patience.py").write_text(textwrap.dedent(code))
    engine = find_games(tmp_path, engines())[0].engine
    if found is None:
        assert engine.name == "python"
        return
    settings = read_settings(engine.settings(tmp_path), tmp_path / "playtester.toml")
    assert (engine.name, settings.game.python) == ("plain", found)
    with playtester.open_game(settings) as game:
        assert game.act("move", {"pile": 1}).text == "A K Q"


class Tug:
    """Pull the rope to your side."""

    players = ("left", "right")
    rope = 0

    def pull(self, strength: int, player: str) -> None:
        self.act_together({player: ("pull", {"strength": strength})})

    def act_together(self, moves) -> None:
        self.rope += sum(
            given["strength"] * (1 if who == "right" else -1) for who, (_, given) in moves.items()
        )

    def show(self) -> str:
        return f"The rope is at {self.rope}"


def test_a_class_whose_players_act_at_once() -> None:
    with playtester.open_game(Tug) as game:
        assert "together" in game.info.can and [action.name for action in game.actions()] == ["pull"]
        seen = game.act_together({"left": ("pull", {"strength": 2}), "right": ("pull", {"strength": 5})})
        assert {one.text for one in seen.values()} == {"The rope is at 3"}


class Seats:
    def __init__(self) -> None:
        self.stones, self.turn = 3, 0

    def take(self, player: int, stones: int = 1) -> None:
        if stones > 2:
            raise ValueError("Two at most.")
        self.stones -= stones
        self.turn = 1 - player

    def __str__(self) -> str:
        return f"{self.stones} stones"


def test_players_with_numbers_and_a_class_that_does_not_name_them() -> None:
    with pytest.raises(PlaytesterError, match="wants a `player`") as error:
        playtester.open_game(Seats)
    assert "players = (0, 1)" in error.value.fix

    class Named(Seats):
        players = (0, 1)

    with playtester.open_game(Named) as game:
        assert game.info.players == ("0", "1") and game.reset().turn == ("0",)
        assert game.act("take", {"stones": 3}, player="0").error == "Two at most."
        assert game.act("take", {"stones": 2}, player="0").turn == ("1",)


def test_init_knows_games_with_a_window(tmp_path) -> None:
    from playtester.engines import engines, find_games

    (tmp_path / "snake.py").write_text("import turtle, random\nturtle.mainloop()\n")
    engine = find_games(tmp_path, engines())[0].engine
    settings = read_settings(engine.settings(tmp_path), tmp_path / "playtester.toml")
    assert (engine.name, settings.game.how, settings.game.command) == ("window", "screen", "python3 snake.py")
