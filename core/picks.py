"""The posted attempts that a newcomer should watch first. `picks.toml` names them, and says why."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from core import replay
from core.rollouts import PostedRollout

FILE = Path(__file__).resolve().parent / "picks.toml"


@dataclass(frozen=True, slots=True)
class Pick:
    run: str
    title: str
    words: str
    step: int
    clip: str = ""

    def picture(self, attempt: PostedRollout) -> bytes:
        saved = replay.saved_frames(attempt.path)
        if self.clip:
            return next(f for f in replay.clip_frames(saved[self.step]) if f.stem == self.clip).read_bytes()
        recorded, _ = replay.open_replay(attempt.path)
        return list(replay.render_states(recorded, saved))[self.step]


def load() -> list[Pick]:
    return [Pick(**data) for data in tomllib.loads(FILE.read_text(encoding="utf-8"))["pick"]]


def among(attempts: Mapping[str, PostedRollout]) -> dict[str, Pick]:
    """Those that are posted here and can be watched."""
    return {p.run: p for p in load() if p.run in attempts and attempts[p.run].record.has_replay}
