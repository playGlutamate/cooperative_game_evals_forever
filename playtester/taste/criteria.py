"""What we ask about the taste of a game: the player while it plays, and the judge when it reads the session.

The questions are open and take a bad answer as gladly as a good one. An answer is what a model says about
itself: it is not a measure of fun.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class Anchor:
    """What a score stands for, so that two judges mean the same by it."""

    score: float
    means: str
    example: str = ""


@dataclass(frozen=True, slots=True)
class Criterion:
    name: str  # short and stable: it stands in transcripts and in taste.json
    title: str
    question: str  # for the player, about the moments just past
    look_for: str  # for the judge
    group: str = ""
    anchors: tuple[Anchor, ...] = ()


CRITERIA: tuple[Criterion, ...] = (
    Criterion(
        "clarity",
        "Clear goal",
        "What are you trying to do right now, and what in the game told you so, or left you guessing?",
        "High: the player names its next aim and points to what showed it. Low: it guesses at the goal or"
        " the rules, tries things only to learn what counts, or finds out late that it had misunderstood.",
    ),
    Criterion(
        "control",
        "Feeling of control",
        "When you last acted, did the game do what you meant? Say what you expected and what happened.",
        "High: results match intentions, and a miss is the player's own. Low: actions are ignored, "
        "surprise it for no reason it can find, or need many tries for one simple intention.",
    ),
    Criterion(
        "feedback",
        "Answers to actions",
        "What did the game show or tell you after your last few actions, and what did you have to work "
        "out alone?",
        "High: the player can tell from the game itself what an action did, and why it failed. Low: "
        "silent failures, or changes that it notices late or only by comparing.",
    ),
    Criterion(
        "challenge",
        "Fair challenge",
        "Where was it hard or easy just now, and was that the game's design or something else in the way?",
        "High: trouble that the player understands, learns from and gets past. Low: a routine without a "
        "decision, a loss it could not see coming, or trouble with the controls instead of the game.",
    ),
    Criterion(
        "curiosity",
        "Curiosity",
        "Is there anything here you want to find out? If there is, name it. If not, say when that stopped.",
        "High: the player asks its own questions about the world and leaves the straight way to answer "
        "them. Low: it only carries out steps. Words without a thing it wants to know count for little.",
    ),
    Criterion(
        "pacing",
        "Variety and pace",
        "Compare this last stretch with the one before: what changed, and what did you only repeat?",
        "High: new situations, choices or places arrive while the old ones are still fresh. Low: long "
        "stretches of the same action, waiting, or so much at once that the player loses track.",
    ),
    Criterion(
        "delight",
        "Delight and surprise",
        "Which moment since you last reflected stands out, for better or worse? If none does, say so.",
        "High: a particular moment that the player did not expect and describes in its own words. Low: "
        "nothing stands out, or only general praise that would fit any game.",
    ),
    Criterion(
        "replay",
        "Wish to go on",
        "If you could stop here with nothing lost, would you go on? What would you do next, or what puts "
        "you off?",
        "High: the player has a plan of its own for more, or for another try. Low: it goes on only "
        "because it was told to, or is glad to be done.",
    ),
)


@dataclass(frozen=True, slots=True)
class Rubric:
    """All that a judge goes by: ours, or a game's own from rubric.py."""

    criteria: tuple[Criterion, ...]
    against: str = ""  # what the maker wants the game to be held against

    @property
    def names(self) -> list[str]:
        return [c.name for c in self.criteria]

    @property
    def fingerprint(self) -> str:
        """Another one means that the judge was asked something else, so the scores cannot be compared."""
        whole = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(whole.encode()).hexdigest()[:12]

    def shown(self) -> str:
        lines = []
        for c in self.criteria:
            lines.append(f"- {c.name} ({c.title}). {c.look_for}")
            for a in c.anchors:
                example = f". For example: {a.example}" if a.example else ""
                lines.append(f"  - {a.score:g}: {a.means.rstrip('.')}{example}")
        return "\n".join(lines)


OURS = Rubric(CRITERIA)
NAMES: tuple[str, ...] = tuple(each.name for each in CRITERIA)


def criterion(name: str) -> Criterion:
    for each in CRITERIA:
        if each.name == name:
            return each
    raise KeyError(f"no criterion is called {name!r}; there are {', '.join(NAMES)}")
