"""Where this package comes from: the one place that knows the address.

It is not on PyPI yet, and the name `playtester` there is not ours. So nothing that we print or write may tell
anybody to install the bare name: that could be somebody else's code. When the package is published, set
ADDRESS to "". Either way tests/playtester/test_texts.py names each text that says the wrong thing.
"""

ADDRESS = "git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"


def package(extra: str = "") -> str:
    """What to give to `pip install` or `uv add`, in quotes: `package("claude")`."""
    name = f"playtester[{extra}]" if extra else "playtester"
    return f'"{name} @ {ADDRESS}"' if ADDRESS else f'"{name}"'
