"""Text games with print() and input(), played without a change to them."""

import textwrap

import pytest

import playtester
from playtester.conformance import Mark, examine
from playtester.engines import engines, find_games
from playtester.settings import load_settings

GUESS = '''
    """Guess my number between 1 and 100."""
    import random, sys, time
    secret, tries = random.randint(1, 100), 0
    print("\\x1b[31mI have a number.\\x1b[0m")
    while True:
        time.sleep(5)
        word = input("Your guess? ")
        if word == "bye": sys.exit()
        if word == "error": sys.exit(3)
        guess, tries = int(word), tries + 1
        if guess == secret: break
        print("Too high." if guess > secret else "Too low.")
    print(f"Right, after {tries} tries!")
'''


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "helpers.py").write_text("def ask(): return input('?')\n")
    (tmp_path / "guess.py").write_text(textwrap.dedent(GUESS))
    (tmp_path / "playtester.toml").write_text(find_games(tmp_path, engines())[0].engine.settings(tmp_path))
    return tmp_path


def test_a_script_is_found_and_played_to_its_end(folder) -> None:
    settings = load_settings(folder)
    assert (settings.game.engine, settings.game.command) == ("console", "python3 guess.py")
    with playtester.open_game(folder) as game:
        assert game.info.about == "Guess my number between 1 and 100."
        assert game.reset().text == "I have a number.\nYour guess?"
        low, high = 1, 100
        while True:
            guess = (low + high) // 2
            seen = game.act("enter", {"text": str(guess)})
            if seen.ended:
                break
            assert seen.text in ("Too high.\nYour guess?", "Too low.\nYour guess?")
            low, high = (low, guess - 1) if "high" in seen.text else (guess + 1, high)
        assert seen.status == "over" and seen.text.startswith("Right, after")
        assert game.act("enter", {"text": "1"}).error == "The game has ended."
        assert game.observe().text == seen.text
        assert game.reset().status == "playing"
        assert game.act("enter", {"text": str(guess)}).text == "Right, after 1 tries!"


def test_a_seed_gives_other_dice(folder) -> None:
    def first_answers(seed: int) -> str:
        game.reset(seed=seed)
        return "".join(game.act("enter", {"text": str(guess)}).text for guess in (20, 40, 60, 80))

    with playtester.open_game(folder) as game:
        answers = [first_answers(seed) for seed in (1, 2, 3, 4, 1)]
    assert answers[0] == answers[-1] and len(set(answers)) > 1


def test_how_a_script_ends(folder) -> None:
    with playtester.open_game(folder) as game:
        assert game.act("enter", {"text": "bye"}).status == "over"
        game.reset()
        with pytest.raises(playtester.GameCrashed, match="exit code 3"):
            game.act("enter", {"text": "error"})
        game.reset()
        with pytest.raises(playtester.GameCrashed) as crash:
            game.act("enter", {"text": "five"})
        assert "ValueError: invalid literal for int()" in crash.value.log


def test_an_adapter_without_a_mistake(folder) -> None:
    code = (folder / "guess.py").read_text().replace("int(word)", "len(word)")
    (folder / "guess.py").write_text(code)
    findings = list(examine(load_settings(folder)))
    assert [finding for finding in findings if finding.mark is Mark.WRONG] == []
