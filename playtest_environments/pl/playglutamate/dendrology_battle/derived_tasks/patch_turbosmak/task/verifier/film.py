"""Save a battle for the replay viewer. The shipped environment has the original ROM, so pictures are kept."""

from __future__ import annotations

import io
from pathlib import Path

from battles import Battle
from compare import FIRST_SLOT
from dendrology_battle import view
from dendrology_battle.env import CHOOSE, ENVIRONMENT_ID, ENVIRONMENT_VERSION, LETTERS
from PIL import Image
from record import HEIGHT, WIDTH, Step

from interfaces import Action, Replay, ReplayStep, Status
from interfaces.serialization import JsonObject, canonical_json

NAME = "TURBOSMAK"


def state(step: Step) -> JsonObject:
    """The game's state as the environment describes it. The submission may have numbered the move anew."""
    seen = view.game_view(step.block)
    if step.block[FIRST_SLOT]:
        seen["moves"][0] |= {"name": NAME, "sap_cost": 0, "enough_sap": True}
    if view.phase(step.block) == view.Phase.MOVES and step.block[0x0D] == 0:
        seen["menu"]["cursor"] = NAME
    return seen


def action(letter: str) -> Action:
    return Action(CHOOSE, 1, {"choice": int(letter)}) if letter.isdigit() else Action(LETTERS[letter])


def png(picture: bytes) -> bytes:
    image = Image.frombytes("RGB", (WIDTH, HEIGHT), picture)
    out = io.BytesIO()
    image.quantize(256, dither=Image.Dither.NONE).save(out, "PNG", optimize=True)
    return out.getvalue()


def save(battle: Battle, steps: list[Step], folder: Path) -> None:
    """Nothing is saved if the ROM's state makes no sense."""
    try:
        states = [state(step) for step in steps]
        outcome = view.status(steps[-1].block)
    except (ValueError, KeyError, IndexError, TypeError):
        return
    played = tuple(ReplayStep(action(s.letter), seen) for s, seen in zip(steps[1:], states[1:], strict=True))
    meta: JsonObject = {"resimulate": False, "seed": battle.seed, "rom": "the submitted patch"}
    replay = Replay(ENVIRONMENT_ID, ENVIRONMENT_VERSION, states[0], played, Status(outcome), meta)
    (folder / "replay.json").write_text(canonical_json(replay.to_json()), encoding="utf-8")
    frames = folder / "frames"
    frames.mkdir(exist_ok=True)
    for number, step in enumerate(steps):
        (frames / f"{number:04}.png").write_bytes(png(step.picture))
        for part, picture in enumerate(step.film):
            (frames / f"{number:04}_{part:02}.png").write_bytes(png(picture))
