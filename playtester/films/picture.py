"""What moves in a film, where it stands still, its light, its cuts, and how its end meets its start.

It looks at small copies of the pictures. Two of them differ at a point if one of red, green and blue differs
there by more than `VISIBLE`. That is more than compression does to a picture that stands still, and less than
a drawn line does.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise, product
from statistics import fmean, median

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from playtester.errors import PlaytesterError
from playtester.films.facts import Area, Cut, Loop, Moment, Motion, Span

LONGEST = 256  # of the small copies
VISIBLE = 12  # of 255
MOVED = 0.0005  # of the picture: a patch of about 32 x 32 in 1080 x 1920
MOVED_MUCH = 0.05
STILL_SECONDS = 0.5
MOMENT_SECONDS = 0.5  # one entry of the timeline
DETAIL_SECONDS = 0.25  # how often we look for edges
CUT = 0.05  # how much a picture must change at least
CUT_STANDS_OUT = 4.0  # how many times more than the pictures around it
AROUND_SECONDS = 0.4
CUTS_APART = 0.15  # seconds: a jump right after a cut belongs to it
FLASH_SECONDS = 0.2  # after a flash the old picture is back so soon
THUMB = (32, 32)
DRAWING = (128, 128)
FIELDS = 8  # across and down: outlines are compared in each of these parts of the picture
FIELD_EMPTY = 0.04  # with fewer points of outline than this share, a field says nothing
FIELD_KEPT = 0.8  # of its outlines, for a field to count as the same
SCENE_KEPT = 0.33  # with a larger share of the fields still the same, it is the same scene


@dataclass(frozen=True, slots=True)
class Box:
    """A part of the picture, in shares of its width and height, that the caller says is covered."""

    name: str
    x: float
    y: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if (
            min(self.x, self.y) < 0
            or min(self.width, self.height) <= 0
            or max(self.x + self.width, self.y + self.height) > 1.0001
        ):
            fix = "give x, y, width and height as shares of the picture, from 0 to 1, such as 0,0.8,1,0.2"
            raise PlaytesterError(f"the area {self.name!r} is not inside the picture", fix)


@dataclass(frozen=True, slots=True)
class Seen:
    motion: Motion
    timeline: tuple[Moment, ...]
    cuts: tuple[Cut, ...]
    loop: Loop
    covered: tuple[Area, ...]
    steps: tuple[float, ...]  # the share that changed when each picture came. The first is 0


@dataclass(slots=True)
class _Count:
    """What lies in one covered area, added up over the film."""

    mask: Image.Image
    area: float
    moved: int = 0
    detail: float = 0.0


def _changed(a: Image.Image, b: Image.Image) -> Image.Image:
    """White where the two differ visibly, else black."""
    red, green, blue = ImageChops.difference(a, b).split()
    most = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return most.point([0] * (VISIBLE + 1) + [255] * (255 - VISIBLE))


def _white(mask: Image.Image) -> int:
    return mask.histogram()[255]


def _differ(a: Image.Image, b: Image.Image) -> float:
    """The mean difference of all values: 1 is from black to white."""
    return fmean(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 255


def _outlines(drawing: Image.Image) -> tuple[Image.Image, Image.Image]:
    """White where the edges of a grey picture are, and the same a point wider. The limit goes with the
    picture's own edges, so a scene that gets darker keeps its outlines."""
    edges = drawing.filter(ImageFilter.FIND_EDGES).crop((1, 1, drawing.width - 1, drawing.height - 1))
    limit = min(254, max(1, int(1.5 * ImageStat.Stat(edges).mean[0])))
    thin = edges.point([0] * (limit + 1) + [255] * (255 - limit))
    return thin, thin.filter(ImageFilter.MaxFilter(3))


def _scene_kept(a: Image.Image, b: Image.Image) -> float:
    """The share of the fields whose outlines are the same in both pictures. Something large that jumps
    changes the fields it leaves and enters, and a camera that jumps changes nearly all."""
    (thin_a, wide_a), (thin_b, wide_b) = _outlines(a), _outlines(b)
    gone = ImageChops.subtract(thin_a, wide_b)
    new = ImageChops.subtract(thin_b, wide_a)
    seen = kept = 0
    for row, column in product(range(FIELDS), repeat=2):
        left, right = (n * thin_a.width // FIELDS for n in (column, column + 1))
        top, bottom = (n * thin_a.height // FIELDS for n in (row, row + 1))
        field = (left, top, right, bottom)
        there = [_white(thin.crop(field)) for thin in (thin_a, thin_b)]
        if max(there) < FIELD_EMPTY * (right - left) * (bottom - top):
            continue
        seen += 1
        lost = [_white(change.crop(field)) for change in (gone, new)]
        kept += all(less <= (1 - FIELD_KEPT) * all_ for less, all_ in zip(lost, there, strict=True))
    return kept / seen if seen else 0.0


def _light(picture: Image.Image) -> tuple[float, float, tuple[float, ...]]:
    """Brightness, colourfulness and the mean colour."""
    red, green, blue = picture.split()
    top = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    bottom = ImageChops.darker(ImageChops.darker(red, green), blue)
    colourful = ImageStat.Stat(ImageChops.subtract(top, bottom)).mean[0] / 255
    return ImageStat.Stat(picture.convert("L")).mean[0] / 255, colourful, tuple(ImageStat.Stat(picture).mean)


def _masks(boxes: Sequence[Box], size: tuple[int, int]) -> dict[str, _Count]:
    """One for each name. Boxes with the same name are one area, and `all` is every one of them together."""
    names = list(dict.fromkeys(box.name for box in boxes))
    groups = {name: [box for box in boxes if box.name == name] for name in names}
    if len(names) > 1:
        if "all" in groups:
            raise PlaytesterError("an area cannot be called `all`: that is what we call them together")
        groups["all"] = list(boxes)
    made = {}
    for name, group in groups.items():
        mask = Image.new("L", size, 0)
        draw = ImageDraw.Draw(mask)
        for box in group:
            left, top = round(box.x * size[0]), round(box.y * size[1])
            right = max(left + 1, round((box.x + box.width) * size[0]))
            bottom = max(top + 1, round((box.y + box.height) * size[1]))
            draw.rectangle((left, top, right - 1, bottom - 1), fill=255)
        made[name] = _Count(mask, _white(mask) / (size[0] * size[1]))
    return made


def _cuts(thumbs: Sequence[Image.Image], drawings: Sequence[Image.Image], fps: float) -> tuple[Cut, ...]:
    jumps = [0.0, *(_differ(a, b) for a, b in pairwise(thumbs))]
    around, flash = max(2, round(AROUND_SECONDS * fps)), max(2, round(FLASH_SECONDS * fps))
    cuts: list[Cut] = []
    for n, jump in enumerate(jumps):
        if jump < CUT:
            continue
        near = sorted([*jumps[max(1, n - around) : n], *jumps[n + 1 : n + 1 + around]])
        # Without the largest: another cut may be close.
        if near[:-1] and (jump < CUT_STANDS_OUT * fmean(near[:-1]) or jump < 2 * near[-2]):
            continue
        before, after = thumbs[max(0, n - flash)], thumbs[min(len(thumbs) - 1, n + flash)]
        if _differ(before, after) < 0.4 * jump:
            continue
        # Light that goes on, or something large that jumps, changes much of a picture, but leaves many
        # outlines where they are.
        if _scene_kept(drawings[n - 1], drawings[n]) > SCENE_KEPT:
            continue
        cut = Cut(round(n / fps, 3), round(jump, 3))
        if cuts and cut.at - cuts[-1].at < CUTS_APART:
            cuts[-1] = max(cuts[-1], cut, key=lambda one: one.strength)
        else:
            cuts.append(cut)
    return tuple(cuts)


def _timeline(
    steps: Sequence[float], lights: Sequence[tuple[float, float, tuple[float, ...]]], fps: float
) -> tuple[Moment, ...]:
    groups: dict[int, list[int]] = {}
    for n in range(len(steps)):
        groups.setdefault(int(n / fps / MOMENT_SECONDS + 1e-6), []).append(n)
    made = []
    for place, group in groups.items():
        # Nothing comes before the first picture, so it has no step.
        moved = [steps[n] for n in group if n > 0] or [0.0]
        colour = [round(fmean(lights[n][2][channel] for n in group)) for channel in range(3)]
        made.append(
            Moment(
                at=round(place * MOMENT_SECONDS, 3),
                movement=round(fmean(moved), 4),
                brightness=round(fmean(lights[n][0] for n in group), 3),
                colourfulness=round(fmean(lights[n][1] for n in group), 3),
                colour="#" + "".join(f"{value:02x}" for value in colour),
            )
        )
    return tuple(made)


def look(pictures: Iterable[Image.Image], fps: float, seconds: float, boxes: Sequence[Box] = ()) -> Seen:
    """Goes through the film once and keeps only small things, so that a long film fits too."""
    first = anchor = last = None
    began, number = 0, -1
    still: list[Span] = []
    steps: list[float] = []
    lights = []
    thumbs: list[Image.Image] = []
    drawings: list[Image.Image] = []
    first_at = much_at = None
    counts: dict[str, _Count] = {}
    all_moved, all_detail = 0, 0.0
    every = max(1, round(DETAIL_SECONDS * fps))

    for number, picture in enumerate(pictures):
        at = number / fps
        pixels = picture.width * picture.height
        lights.append(_light(picture))
        thumbs.append(picture.resize(THUMB, Image.Resampling.BOX))
        drawings.append(picture.convert("L").resize(DRAWING, Image.Resampling.BOX))
        if first is None or anchor is None or last is None:
            first = anchor = picture
            counts = _masks(boxes, picture.size)
            steps.append(0.0)
        else:
            moved = _changed(last, picture)
            white = _white(moved)
            steps.append(white / pixels)
            all_moved += white
            for count in counts.values():
                count.moved += _white(ImageChops.multiply(moved, count.mask))
            # Compared with the picture where the stillness began, a slow drift adds up and is seen.
            if _white(_changed(anchor, picture)) / pixels >= MOVED:
                if at - began / fps >= STILL_SECONDS:
                    still.append(Span(round(began / fps, 3), round(at, 3)))
                anchor, began = picture, number
                first_at = at if first_at is None else first_at
            if much_at is None and _white(_changed(first, picture)) / pixels >= MOVED_MUCH:
                much_at = at
        if counts and number % every == 0:
            edges = picture.convert("L").filter(ImageFilter.FIND_EDGES)
            # The filter leaves the outermost points as they are, and they are not edges.
            ImageDraw.Draw(edges).rectangle((0, 0, edges.width - 1, edges.height - 1), outline=0)
            all_detail += ImageStat.Stat(edges).sum[0]
            for count in counts.values():
                count.detail += ImageStat.Stat(edges, count.mask).sum[0]
        last = picture

    if first is None or last is None:
        raise PlaytesterError("the film has no pictures")
    if seconds - began / fps >= STILL_SECONDS:
        still.append(Span(round(began / fps, 3), round(seconds, 3)))
    seam = _white(_changed(last, first)) / (first.width * first.height)
    real = [step for step in steps if step >= MOVED]
    usual = median(real) if real else None
    return Seen(
        motion=Motion(
            first_movement_at=None if first_at is None else round(first_at, 3),
            first_big_movement_at=None if much_at is None else round(much_at, 3),
            still=tuple(still),
            share_still=round(min(1.0, sum(s.end - s.start for s in still) / seconds), 3) if seconds else 0.0,
            mean=round(fmean(steps[1:]), 4) if number else 0.0,
        ),
        timeline=_timeline(steps, lights, fps),
        cuts=_cuts(thumbs, drawings, fps),
        loop=Loop(
            changes=round(seam, 4),
            usual_step=None if usual is None else round(usual, 4),
            ratio=None if usual is None else round(seam / usual, 2),
            level_change_db=None,
        ),
        covered=tuple(
            Area(
                name,
                share_of_picture=round(count.area, 4),
                share_of_movement=round(count.moved / all_moved, 4) if all_moved else None,
                share_of_detail=round(count.detail / all_detail, 4) if all_detail else None,
            )
            for name, count in counts.items()
        ),
        steps=tuple(steps),
    )
