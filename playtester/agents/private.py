"""Keeps a person's email address out of a playtest.

Claude Code tells its model the address of the account it runs on, and has no switch against that. A game that
asks for a name or an address could get it, and then it would stand in the record, in pictures and in a report
that is meant to be passed on. We need not know the address: any that the game has not shown is kept back.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from typing import Any

ADDRESS = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")
# These belong to nobody (RFC 2606), so a player may make one up.
NOBODYS = re.compile(r"[@.](example(\.(com|org|net))?|test|invalid)$", re.IGNORECASE)
HIDDEN = "[an email address]"
WHY = (
    "it contains an email address that the game has not shown, and that could be a real person's. "
    "If the game wants one, make one up that ends in @example.com"
)


def addresses(text: str) -> set[str]:
    return {found.lower() for found in ADDRESS.findall(text)}


def without_addresses(value: Any, shown: Collection[str]) -> Any:
    """The same text, or JSON with texts in it, without the addresses that are not in `shown`."""
    match value:
        case str():
            return ADDRESS.sub(
                lambda m: m[0] if m[0].lower() in shown or NOBODYS.search(m[0]) else HIDDEN, value
            )
        case list():
            return [without_addresses(one, shown) for one in value]
        case dict():
            return {without_addresses(k, shown): without_addresses(v, shown) for k, v in value.items()}
    return value
