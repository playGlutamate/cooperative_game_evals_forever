"""Which model really answered. A server can put another one in the place of the one that was asked for."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from playtester.agents.interface import PlayerError, UsageError

FAMILY = re.compile(r"\b(opus|sonnet|haiku|fable)\b")
# What servers put behind the name of the same model: [1m], a date, -latest or a version.
ENDING = re.compile(r"(\[[^\]]*\]|[-@](\d{8}|latest)|-v\d+(:\d+)?)$")

DATED = re.compile(r"-\d{4}-\d{2}-\d{2}$")  # as OpenAI writes it
NO_MODEL = ("random", "script:", "replay:")  # they always play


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


def is_same(wanted: str, got: str) -> bool:
    """Whether `got` is surely the model `wanted`. A name that we cannot place is not."""
    if short_name(wanted) and short_name(got):
        return not is_another(wanted, got)
    one, other = (name.strip().lower().removeprefix("claude:") for name in (wanted, got))
    return other in (one, one.removeprefix("openai:")) or DATED.sub("", other) == one.removeprefix("openai:")


def refuse_others(model: str, allowed: Sequence[str], section: str) -> None:
    """Raises UsageError if the game does not let this model do it. An empty list lets everybody."""
    if not allowed or model.startswith(NO_MODEL) or any(is_same(one, model) for one in allowed):
        return
    raise UsageError(
        f"{model or 'nobody'} is not allowed here: `allowed` under [{section}] in playtester.toml names "
        f"{', '.join(allowed)}",
        "choose one of these, or change the list",
    )


@dataclass(slots=True)
class Answering:
    """Who has answered in one conversation, or in several with the same model."""

    asked: str
    allowed: Sequence[str] = ()  # empty: everybody
    by: list[str] = field(default_factory=list)

    def heard(self, model: str) -> None:
        """Raises PlayerError if it is another model than the one that was asked for, or one not allowed."""
        if model not in self.by:
            self.by.append(model)
        if is_another(self.asked, model):
            raise PlayerError(
                f"{self.asked} was asked for, but {model} answered", "try again later, or ask for that model"
            )
        if self.allowed and not any(is_same(one, model) for one in self.allowed):
            raise PlayerError(
                f"{model} answered, which `allowed` in playtester.toml does not name",
                "if your server only has another name for a model that you allow, add that name",
            )

    def check_known(self) -> None:
        """At the end. Where only some models are allowed, an answer without a name does not count."""
        if self.allowed and not self.by:
            raise PlayerError(
                f"the server did not say whether it was {self.asked} that answered",
                "`allowed` in playtester.toml needs a server that names its model",
            )
