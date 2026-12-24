"""Which model really answered. A server can put another one in the place of the one that was asked for."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from playtester.agents.interface import PlayerError

FAMILY = re.compile(r"\b(opus|sonnet|haiku|fable)\b")
# What servers put behind the name of the same model: [1m], a date, -latest or a version.
ENDING = re.compile(r"(\[[^\]]*\]|[-@](\d{8}|latest)|-v\d+(:\d+)?)$")


def short_name(model: str) -> str:
    """The name of a Claude model without what a server or an address adds. Empty for all other models."""
    name = model.strip().lower()
    if not FAMILY.search(name) and "claude-" not in name:
        return ""
    name = name[max(name.find("claude-"), 0) :]
    while (shorter := ENDING.sub("", name)) != name:
        name = shorter
    return name


def is_another(asked: str, answered: str) -> bool:
    """Whether a Claude model was asked for, and a different one answered.

    False if we cannot tell: servers that speak OpenAI's API name their models as they like.
    """
    wanted, got = short_name(asked), short_name(answered)
    if not wanted or not got or wanted == got:
        return False
    family = FAMILY.search(wanted)
    if family and not re.search(r"\d", wanted):  # an alias, such as `opus`, is any model of its family
        return family[1] not in got
    return True


@dataclass(slots=True)
class Answering:
    """Who has answered in one conversation, or in several with the same model."""

    asked: str
    by: list[str] = field(default_factory=list)

    def heard(self, model: str) -> None:
        """Raises PlayerError if it is another model than the one that was asked for."""
        if model not in self.by:
            self.by.append(model)
        if is_another(self.asked, model):
            raise PlayerError(
                f"{self.asked} was asked for, but {model} answered", "try again later, or ask for that model"
            )
