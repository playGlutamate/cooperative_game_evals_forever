"""The films that compose.py can score and check.py can measure."""

from dataclasses import dataclass
from pathlib import Path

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


FILMS = {
    "trailer": Film(
        timeline=VIDEO / "timeline.js",
        score=song.CARROT,
        cues=HERE / "cues.json",
        theme="theme.wav",
        parts={
            "all": (0, 16),
            "hook": (0, 2),
            "play": (2.5, 3.5),
            "view": (5, 7.5),
            "team": (7.5, 9.5),
            "holes": (10.5, 13),
            "finale": (13, 15),
        },
        downbeats=(0, 2, 2.125, 2.5, 4.5, 5, 7, 7.5, 10.5, 12.5, 13, 15),
        steady=(13, 14),
        breaths=(2.5, 13),
    ),
}
