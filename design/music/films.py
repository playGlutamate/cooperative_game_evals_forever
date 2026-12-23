"""The films that compose.py can score and check.py can measure."""

from dataclasses import dataclass
from pathlib import Path

import dendrology
import song

HERE = Path(__file__).resolve().parent
VIDEO = HERE.parent / "video" / "src"


@dataclass(frozen=True)
class Film:
    timeline: Path
    score: song.Score
    cues: Path
    theme: str
    """The file name of the music without effects."""
    parts: dict[str, tuple[float, float]]
    """Stretches of bars whose spectrum check.py prints."""
    downbeats: tuple[float, ...]
    """Bars on which a hit must land."""
    steady: tuple[float, ...]
    """Bars in which every beat has a hit."""
    breaths: tuple[float, ...]
    """Bars that a short silence leads into."""
    flows: tuple[tuple[float, float], ...] = ()
    """Stretches of bars in which the band must never stop."""


FILMS = {
    "trailer": Film(
        timeline=VIDEO / "timeline.js",
        score=song.CARROT,
        cues=HERE / "cues.json",
        theme="theme.wav",
        parts={
            "all": (0, 16),
            "hook": (0, 2),
            "play": (2.5, 5.5),
            "view": (5.5, 8),
            "team": (8, 10),
            "holes": (11, 13.5),
            "finale": (13.5, 15),
        },
        downbeats=(0, 1.875, 2.5, 5, 5.5, 7.5, 8, 11, 13, 13.5, 14.5, 14.75, 15),
        steady=(13.5,),
        breaths=(13.5,),
        flows=((2.5, 5.5),),
    ),
    "dendrology": Film(
        timeline=VIDEO / "dendrology" / "timeline.js",
        score=dendrology.SCORE,
        cues=HERE / "dendrology_cues.json",
        theme="dendrology_theme.wav",
        parts={
            "all": (0, 25.5),
            "intro": (0, 3.5),
            "blind": (3.5, 6.5),
            "eyes": (6.5, 9.5),
            "sound": (9.5, 11.375),
            "screen": (12.5, 14.5),
            "sprites": (14.5, 16.5),
            "duel": (16.5, 20),
            "change": (20, 23),
            "outro": (23, 24.5),
        },
        downbeats=tuple(
            i / 2 for i in (0, 5, 7, 12, 13, 18, 19, 24, 25, 28, 29, 32, 33, 36, 37, 39, 40, 45, 46, 49)
        ),
        steady=(23,),
        breaths=(),
        flows=((0, 11.375), (12, 24.5)),
    ),
}
