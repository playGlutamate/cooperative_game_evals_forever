"""A picture of one attempt to share: a moment of the game, the task, who played and how it went."""

from __future__ import annotations

import argparse
import io
import math
import sys
from collections.abc import Sequence
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont

from core.models import VERSUS
from core.replay import display_names, open_replay, render_states, saved_frames, seat_labels
from interfaces import Replay, RolloutRecord

SIZE = (1200, 630)  # what link previews show without cutting
INK, PAPER, SOFT = "#0b0d12", "#fbf8ef", "#b5b8c2"
WIN, FAIL, GOLD = "#46e08a", "#ff6b79", "#ffd23f"
EDGE = 44
PICTURE = (720, SIZE[1])
# How a run ended, if not by itself. It is said even if what the agent left behind passed.
ENDINGS = {"timeout": "Stopped at the time limit", "infra_error": "The run broke off"}
TITLE_SIZES = (46, 40, 34)  # the first that needs at most four lines
FOOTER = "cooperative_game_evals_forever"
LOOP = ((0.0, "#ffd23f"), (0.45, "#ff5a1f"), (0.75, "#ff2e63"), (1.0, "#be6eff"))
LOGO_WIDTH = 92

type Font = ImageFont.FreeTypeFont | ImageFont.ImageFont


def _font(size: int) -> Font:
    return ImageFont.load_default(size)


def _wrap(text: str, font: Font, width: int) -> list[str]:
    """Breaks at spaces, and inside a word only if the word alone is too wide, as model names can be."""
    lines = [""]
    for word in text.split():
        joined = f"{lines[-1]} {word}".strip()
        if font.getlength(joined) <= width:
            lines[-1] = joined
            continue
        if lines[-1]:
            lines.append("")
        for letter in word:
            if font.getlength(lines[-1] + letter) > width:
                lines.append("")
            lines[-1] += letter
    return lines


def _fit(png: bytes) -> Image.Image:
    """As large as the space allows. Pixel art stays crisp if a whole number of times nearly fills it."""
    with Image.open(io.BytesIO(png)) as image:
        picture = image.convert("RGB")
    room = min(PICTURE[0] / picture.width, PICTURE[1] / picture.height)
    scale = math.floor(room)
    if scale >= 0.8 * room:
        return picture.resize((picture.width * scale, picture.height * scale), Image.Resampling.NEAREST)
    size = (max(1, round(picture.width * room)), max(1, round(picture.height * room)))
    return picture.resize(size, Image.Resampling.LANCZOS)


def _badge(record: RolloutRecord) -> tuple[str, str]:
    if not record.verdict.passed:
        return "Not passed", FAIL
    return ("Match finished", GOLD) if VERSUS in record.model else ("Passed", WIN)


def _logo() -> Image.Image:
    """The endless loop of `docs/media/logo.svg`, small. Drawn here, because Pillow reads no SVG."""
    half, steps = 200, 720
    big = Image.new("RGBA", (2 * half + 48, 208))
    pen = ImageDraw.Draw(big)
    for step in range(steps):
        turn = 2 * math.pi * step / steps
        reach = half / (1 + math.sin(turn) ** 2)
        x, y = reach * math.cos(turn), 1.04 * reach * math.sin(turn) * math.cos(turn)
        # The colours run along a slanted line from the left end to the right one.
        place = min(1.0, max(0.0, 0.5 + (x * 200 + y * 52) / (2 * (200**2 + 52**2))))
        colour = _between(LOOP, place)
        at_x, at_y = x + big.width / 2, y + big.height / 2
        pen.ellipse((at_x - 23, at_y - 23, at_x + 23, at_y + 23), fill=colour)
    return big.resize((LOGO_WIDTH, big.height * LOGO_WIDTH // big.width), Image.Resampling.LANCZOS)


def _between(stops: Sequence[tuple[float, str]], place: float) -> tuple[int, ...]:
    """The colour at one place of a gradient."""
    for (start, first), (end, second) in pairwise(stops):
        if place <= end:
            share = (place - start) / (end - start)
            pair = zip(ImageColor.getrgb(first), ImageColor.getrgb(second), strict=True)
            return tuple(round(a + (b - a) * share) for a, b in pair)
    raise ValueError(f"a place must be from 0 to 1, got {place}")


def _players(replay: Replay, record: RolloutRecord) -> list[str]:
    team = len(record.agents)
    alone = f"{team} agents: {record.model}" if team > 1 else record.model
    return seat_labels(replay, record) or [alone]


def draw_card(replay: Replay, record: RolloutRecord, png: bytes) -> bytes:
    """`png` is the moment to show. Everything else on the card is read from the record."""
    card = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(card)
    picture = _fit(png)
    card.paste(picture, (0, (SIZE[1] - picture.height) // 2))
    left = picture.width + EDGE
    width = SIZE[0] - EDGE - left
    names = display_names(replay, record)
    y = EDGE

    def write(text: str, size: int, colour: str, after: int, most: int, weight: int = 0) -> None:
        nonlocal y
        font = _font(size)
        lines = _wrap(text, font, width)
        if len(lines) > most:
            lines = [*lines[: most - 1], lines[most - 1].rstrip(" ,.:") + "..."]
        for line in lines:
            draw.text((left, y), line, font=font, fill=colour, stroke_width=weight, stroke_fill=colour)
            y += round(size * 1.18)
        y += after

    write(names["game"] or "", 24, SOFT, 10, 2)
    title = names["task"] or ""
    size = next((s for s in TITLE_SIZES if len(_wrap(title, _font(s), width)) <= 4), TITLE_SIZES[-1])
    write(title, size, PAPER, 22, 5, weight=1)
    word, colour = _badge(record)
    font = _font(26)
    draw.rounded_rectangle((left, y, left + font.getlength(word) + 28, y + 42), 7, fill=colour)
    draw.text((left + 14, y + 21), word, font=font, fill=INK, anchor="lm")
    y += 60
    for player in _players(replay, record):
        write(player, 26, PAPER, 2, 2)
    y += 6
    if record.status in ENDINGS:
        write(ENDINGS[record.status], 24, GOLD, 2, 1)
    summary = record.verdict.summary
    write(summary[:1].upper() + summary[1:], 24, SOFT, 0, 3)
    logo = _logo()
    card.paste(logo, (left, SIZE[1] - EDGE + 4 - logo.height), logo)
    left += logo.width + 16
    footer = [*_wrap(names["art"] or "", _font(17), width - logo.width - 16), FOOTER]
    for up, line in enumerate(reversed(footer)):
        draw.text((left, SIZE[1] - EDGE - 25 * up), line, font=_font(17), fill=SOFT, anchor="ls")
    out = io.BytesIO()
    card.save(out, "PNG", optimize=True)
    return out.getvalue()


def pick_step(pictures: Sequence[bytes]) -> int:
    """The middle of the game, or the nearest moment that does not look like the start."""
    middle = len(pictures) // 2
    changed = [n for n, picture in enumerate(pictures) if picture != pictures[0]]
    return min(changed, key=lambda n: abs(n - middle), default=middle)


def default_card(folder: Path) -> bytes:
    """The card of a posted attempt, at the moment that `card` picks by itself."""
    replay, record = open_replay(folder)
    if record is None:
        raise ValueError(f"{folder} has no rollout.json")
    pictures = list(render_states(replay, saved_frames(folder)))
    return draw_card(replay, record, pictures[pick_step(pictures)])


def cmd_card(args: argparse.Namespace) -> bool:
    if not (args.path / "replay.json").is_file():
        sys.exit(f"{args.path} has no replay.json: no game was played in it, so there is nothing to show")
    replay, record = open_replay(args.path)
    if record is None:
        sys.exit(f"{args.path} has no rollout.json, so there is no result to put on a card")
    pictures = list(render_states(replay, saved_frames(args.path)))
    step = pick_step(pictures) if args.step is None else args.step
    if not 0 <= step < len(pictures):
        sys.exit(f"--step must be from 0 to {len(pictures) - 1}, got {step}")
    args.out.write_bytes(draw_card(replay, record, pictures[step]))
    print(f"wrote {args.out} (move {step} of {len(pictures) - 1}; choose another with --step)")
    return True


def add_commands(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    card = commands.add_parser("card", help="make a picture of an attempt to share")
    card.add_argument("path", type=Path, help="a rollout folder with a replay")
    card.add_argument("out", type=Path, help="the PNG file to write")
    card.add_argument("--step", type=int, help="the move to show. Default: the middle of the game")
    card.set_defaults(run=cmd_card)
