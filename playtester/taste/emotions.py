"""The reactions that the judge looks for, in the words of players that we have read.

They come from the eight recorded attempts in this repository in which an agent plays a game: Carrot Count
Sheep (`basic_play_test`, `play_visual`) and the dendrology battle (`play_with_state`, `play_from_images`),
each played by a small and a large model. Five were won, two lost, one given up. In so many of the eight we
found each reaction, with one quote for each session in tests/playtester/test_taste_judge.py:

    confusion 8, curiosity 6, frustration 5, joy 4, satisfaction 4, impressed 4, boredom 3, surprise 2,
    tension 2, disappointment 1

That is one reader's count and no measurement. Amusement did not occur, and pride only as satisfaction with
a plan that worked, so neither has a bucket. Most reactions stand in the note after the play, and few in the
play itself: that is what the taste mode is for. Attempts that are no play, such as taking sounds out of a
ROM, are left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Tone = Literal["good", "bad", "mixed"]


@dataclass(frozen=True, slots=True)
class Emotion:
    name: str
    tone: Tone
    meaning: str


EMOTIONS = (
    Emotion("curiosity", "good", "It wonders about something in the game, and tries it out to see."),
    Emotion("joy", "good", "It enjoys the moment itself: this is fun, exciting or a pleasure."),
    Emotion("satisfaction", "good", "It worked something out, or its plan came off, and that feels good."),
    Emotion("impressed", "good", "It admires how the game is made: a clever idea, the art, a nice detail."),
    Emotion("tension", "mixed", "Something is at stake and could go wrong: a close fight, a last chance."),
    Emotion("surprise", "mixed", "The game did something that it had not expected, for better or worse."),
    Emotion("confusion", "bad", "It does not understand what happened, what to do, or what something means."),
    Emotion("frustration", "bad", "It is held up or treated unfairly: blocked, stuck, punished for nothing."),
    Emotion("boredom", "bad", "Nothing is new or at stake: repetition, waiting, going through the motions."),
    Emotion("disappointment", "bad", "Something fell short of what it had hoped for: a flat ending, a loss."),
)  # fmt: skip
NAMES = tuple(emotion.name for emotion in EMOTIONS)
TONES: dict[str, Tone] = {emotion.name: emotion.tone for emotion in EMOTIONS}
