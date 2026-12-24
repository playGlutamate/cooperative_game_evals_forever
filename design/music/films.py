"""The films that compose.py can score and check.py can measure."""

from dataclasses import dataclass
from pathlib import Path

import dendrology
import fun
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
        downbeats=(
            *(
                0,
                2.5,
                3.5,
                6,
                6.5,
                9,
                9.5,
                12,
                12.5,
                13.875,
                14.5,
                15.875,
                16.5,
                18.4375,
                19.4375,
                20,
                22.4375,
            ),
            *(23, 24.5),
        ),
        steady=(23,),
        breaths=(),
        flows=((0, 11.375), (12, 24.5)),
    ),
    "fun": Film(
        timeline=VIDEO / "fun" / "timeline.js",
        score=fun.SCORE,
        cues=HERE / "fun_cues.json",
        theme="fun_theme.wav",
        parts={
            "all": (0, 32),
            "hook": (0, 4),
            "prompt": (4, 7.5),
            "play": (7.5, 11.5),
            "aloud": (11.5, 15.5),
            "judge": (15.5, 20),
            "improve": (20, 23.5),
            "land": (23.5, 26.5),
            "again": (26.5, 29.5),
            "end": (29.5, 32),
        },
        downbeats=(
            *(2, 4, 6, 7.5, 9.5, 11.5, 13.5, 15.5),
            *(16.5, 17, 17.5, 18, 18.5, 19),
            *(20, 23.5, 25.5, 26.5, 29.5),
        ),
        steady=(26.5,),
        breaths=(2, 7.5, 25.5),
        flows=((7.5, 11.5), (15.5, 20), (25.5, 29.5)),
    ),
}
