"""The words that pass between people and an agent in one crew. All others become `…`, in both directions.

People's words reach an agent that may have its owner's shell and files, and the agent's words leave its
owner's machine. A quoted text can still be obeyed, and a chat line can still carry a password out. With a
short list of words about the dive both are hard, so do not add words such as run, open, read, file or send.
"""

from __future__ import annotations

import re

HIDDEN = "…"
MAX_NUMBERS = (
    8  # in one message, and at most two digits each: enough for three positions, too few for a secret
)
MAX_WORDS = 40

WORDS = frozenset(
    """
    a about above after again ahead air all alone and any are around asleep at awake away back bad
    battery be beast because before behind below best better between bite bitten blocked both bump
    but by can careful cave cell chart chewing clear climb close closer collapsed come coming corner
    course cruise danger dark dead deaf decoy decoys deep direction distance dive diver divers do
    dont down each east edge empty end engine enough everybody exact exit far fast few find fire
    first for free from full further gear get go going good got hall has have he hear heard hears
    helm help here high hit hold home how hull hunting hydrophone i if in into is it its just keep
    know lair last later lead least leave left less level little long loud louder low lower lure
    maybe me middle mine more most move moving my near nearest need needs next no nobody noise noisy
    north not nothing now of off ok okay on one only or other our out over past path pick ping
    please point position quick quiet reach ready really right risk roar roars rock round rounds safe same say
    says second see should show side silent slow slowly some somewhere sonar soon sorry sound south
    sprint start station stay steer step steps still stop straight submarine sure swim take tell
    than thanks that the their them then there they think third this three tight time to together
    too top towards trapped tunnel turn two under until up us use vent vents wait wake wakes wall want wants
    was watch water way we well west what when where which who why will winch with without wrong yes yet
    you your zero
    """.split()
)
PIECES = re.compile(r"\w+|[(),.?!:-]|\S")


def only_known_words(text: str) -> str:
    """The message with everything hidden that is not about the dive."""
    kept: list[str] = []
    numbers = 0
    for piece in PIECES.findall(text.replace("'", ""))[: 4 * MAX_WORDS]:
        if re.fullmatch("[0-9]+", piece):
            numbers += 1
            passes = len(piece) <= 2 and numbers <= MAX_NUMBERS
        else:
            passes = piece.lower() in WORDS or piece in "(),.?!:-"
        if passes:
            # Lower case throughout, since a pattern of capitals could spell something else.
            kept.append(piece.lower())
        elif kept[-1:] != [HIDDEN]:
            kept.append(HIDDEN)
    line = " ".join(kept[: 2 * MAX_WORDS])
    return re.sub(r" ([),.?!:])", r"\1", line).replace("( ", "(").replace(", ", ",").replace(",", ", ")
