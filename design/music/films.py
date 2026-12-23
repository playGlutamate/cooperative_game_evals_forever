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
        downbeats=(0, 2, 2.125, 2.5, 3.5, 4.5, 4.75, 5.5, 7.5, 8, 11, 13, 13.5, 14.5, 14.75, 15),
        steady=(13.5,),
        breaths=(2.5, 13.5),
        flows=((2.5, 5.5),),
    ),
    "dendrology": Film(
        timeline=VIDEO / "dendrology" / "timeline.js",
        score=dendrology.SCORE,
        cues=HERE / "dendrology_cues.json",
        theme="dendrology_theme.wav",
        parts={
            "all": (0, 22.5),
            "intro": (0, 2),
            "blind": (2.5, 5),
            "eyes": (5, 8),
            "sound": (8, 10.5),
            "screen": (10.5, 12),
            "sprites": (12, 13.5),
            "duel": (13.5, 17),
            "change": (17, 19.5),
            "outro": (19.5, 21.5),
        },
        downbeats=(
            0,
            1,
            2,
            2.5,
            4.5,
            5,
            7.5,
            8,
            10,
            10.5,
            11.5,
            12,
            13,
            13.5,
            16.5,
            17,
            18.75,
            19,
            19.5,
            21.5,
        ),
        steady=(19.5, 20.5),
        breaths=(2.5, 19.5),
    ),
}
