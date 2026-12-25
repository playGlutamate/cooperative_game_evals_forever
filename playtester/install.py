"""Where this package comes from: the one place that knows its name on PyPI and its address.

On PyPI it is called NAME. The command and the module are `playtester`, a name on PyPI that is not ours. So
nothing that we print or write may tell anybody to install that: it could be somebody else's code.
ADDRESS is "" because NAME is published. To install from another place, write its address there and in the
texts: tests/playtester/test_texts.py names each text that says something else.
"""

NAME = "cooperative-game-evals-forever"
ADDRESS = ""


def package(extra: str = "") -> str:
    """What to give to `pip install` or `uv add`, in quotes: `package("claude")`."""
    name = f"{NAME}[{extra}]" if extra else NAME
    return f'"{name} @ {ADDRESS}"' if ADDRESS else f'"{name}"'
