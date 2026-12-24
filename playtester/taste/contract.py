"""The files that the parts of `taste` hand to each other. Each lies in the folder of its run.

    transcript.jsonl  -> judge   -> taste.json         what the player felt, and where
    taste.json + code -> improve -> improvements.json  what to change in the game, most useful first

Every quote is the player's own words, copied from the transcript. Nothing here is a measure of fun.
"""

from __future__ import annotations

from dataclasses import dataclass

from playtester.taste.criteria import Criterion

TASTE_FILE, TASTE_SCHEMA = "taste.json", "playtester-taste/1"
IMPROVEMENTS_FILE, IMPROVEMENTS_SCHEMA = "improvements.json", "playtester-improvements/1"

# In transcript.jsonl, a player's reflection is a line of this kind, written by the taste mode.
REFLECTION = "reflection"


@dataclass(frozen=True, slots=True)
class Moment:
    """One emotional reaction. `quote` stands word for word in the transcript, or the moment is dropped."""

    player: str
    action: int
    emotion: str  # a name from emotions.py
    strength: float  # 0 to 1
    quote: str
    cause: str  # what in the game set it off, in one sentence
    frame: str = ""  # path of the picture in the run's folder


@dataclass(frozen=True, slots=True)
class Shot:
    """A picture that a player saw, and when."""

    player: str
    action: int
    frame: str  # path of the picture in the run's folder


@dataclass(frozen=True, slots=True)
class Verdict:
    """One criterion, for the whole session."""

    criterion: str
    score: float | None  # 0 to 1, or None if the session does not show it
    why: str
    moments: tuple[int, ...] = ()  # places in the list of moments that support it
    pictures: tuple[int, ...] = ()  # places in the list of pictures that support it


@dataclass(frozen=True, slots=True)
class Observed:
    """Something that the judge saw in a picture itself, whether or not the player spoke of it."""

    picture: int  # its place in the list of pictures
    criterion: str
    what: str
    where: str  # in the picture


@dataclass(frozen=True, slots=True)
class Taste:
    run: str
    game: str
    player_model: str
    judge_model: str
    summary: str
    moments: tuple[Moment, ...]
    verdicts: tuple[Verdict, ...]
    dropped: int = 0  # moments whose quote was not in the transcript
    answered_by: tuple[str, ...] = ()  # the models that judged, as their server names them. Empty: not known
    pictures: tuple[Shot, ...] = ()  # that the judge has seen, in the order of the session
    pictures_taken: int = 0  # how many there were to choose from
    observations: tuple[Observed, ...] = ()
    against: str = ""  # what the game was held against, in its maker's words
    criteria: tuple[Criterion, ...] = ()  # as the judge got them
    fingerprint: str = ""  # of these two. Compare the scores of two runs only if it is the same
    cost: float | None = None  # dollars for the judge, as far as it is known


@dataclass(frozen=True, slots=True)
class Improvement:
    title: str
    problem: str
    change: str  # concrete enough to build
    files: tuple[str, ...]  # that exist in the game's folder
    moments: tuple[int, ...]  # evidence, places in Taste.moments
    helps: tuple[str, ...]  # "people", "agents"
    effort: str  # small, medium, large
    check: str  # how the next playtest shows whether it worked
