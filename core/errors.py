"""The two kinds of failure that are nobody's result, and how to say what was probably meant."""

import difflib
from collections.abc import Sequence

FEW = 12  # names that still fit into a message


class InfraError(RuntimeError):
    """The harness failed, not the agent. Such runs are never scored."""


class UsageError(ValueError):
    """Something the person typed. The command line shows the message without a traceback."""


def suggest(name: str, shown: Sequence[str], known: Sequence[str] = ()) -> str:
    """Ends an error message with the names that were probably meant, or else with `shown`."""
    everything = known or shown
    near = [k for k in everything if name and name in k][:5] or difflib.get_close_matches(
        name, everything, n=3
    )
    if near:
        return f"Did you mean {' or '.join(near)}?"
    if len(shown) > FEW:
        return f"There are {len(shown)}: `uv run python -m core.cli list` shows them."
    return f"There is: {', '.join(shown)}."
