"""How loud a film is, where it is silent, when sounds begin, and whether something moves at that moment."""

from __future__ import annotations

import math
import re
import sys
from array import array
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from playtester.films.facts import Span
from playtester.films.media import Film, heard

RATE = 16000
HOP = 160  # samples: one level for each hundredth of a second
HOPS = RATE // HOP  # in a second
BANDS = 3  # low, middle, high: a click is found above a bass, and a thump below a flute
# Loudness is measured on the sound as it is. The rest is for our ears: one channel, in three bands.
GRAPH = (
    "ebur128=peak=true:framelog=quiet,aresample={rate}:async=1:first_pts=0,aformat=channel_layouts=mono,"
    "asplit=3[a][b][c];[a]lowpass=f=250[low];[b]highpass=f=250,lowpass=f=2500[middle];[c]highpass=f=2500[high];"
    "[low][middle][high]amerge=inputs=3"
)
FLOOR = -90.0  # dB: we call nothing quieter than this
SILENT = -50.0  # dB, for the loudest of the bands
SILENT_SECONDS = 0.3
ONSET_DB = 6.0  # how much louder than just before
ONSET_LEAST = -40.0  # dB: anything quieter is not an event
ONSET_APART = 0.1  # seconds
EDGE_SECONDS = 0.1  # at the end and at the start, for the loop
NEAR = 0.1  # seconds between a sound and a movement that belong together: about three pictures
MOVES = 0.002  # the least share of the picture, over a tenth of a second, that is a movement here
STANDS_OUT = 2.0  # movement starts, stops or jumps if it is so many times more, or less, than just before


@dataclass(frozen=True, slots=True)
class Heard:
    integrated_lufs: float | None
    loudness_range_lu: float | None
    true_peak_dbtp: float | None
    silences: tuple[Span, ...]
    share_silent: float
    onsets: tuple[float, ...]
    level_change_db: float


def _db(power: float) -> float:
    return max(FLOOR, 10 * math.log10(power / 32768**2)) if power > 0 else FLOOR


def _levels(samples: bytes) -> list[tuple[float, ...]]:
    """The power of each band in each hundredth of a second."""
    values = array("h", samples[: len(samples) // (2 * BANDS) * 2 * BANDS])
    if sys.byteorder == "big":
        values.byteswap()
    bands = [values[band::BANDS] for band in range(BANDS)]
    return [
        tuple(sum(v * v for v in band[start : start + HOP]) / HOP for band in bands)
        for start in range(0, len(bands[0]) - HOP + 1, HOP)
    ]


def _said(text: str, name: str) -> float | None:
    """A number from the summary of ebur128, which comes last."""
    found = re.findall(rf"^\s*{name}:\s+(\S+) (?:LUFS|LU|dBFS)", text, re.MULTILINE)
    value = float(found[-1]) if found else -math.inf
    return round(value, 1) if math.isfinite(value) else None


def _silences(levels: Sequence[tuple[float, ...]]) -> tuple[Span, ...]:
    spans, began = [], None
    for n, bands in enumerate([*levels, (32768.0**2,)]):
        if _db(max(bands)) < SILENT:
            began = n if began is None else began
        elif began is not None:
            if (n - began) / HOPS >= SILENT_SECONDS:
                spans.append(Span(began / HOPS, n / HOPS))
            began = None
    return tuple(spans)


def _onsets(levels: Sequence[tuple[float, ...]]) -> tuple[float, ...]:
    """Where the level of a band jumps: 0.03 s from now against the loudest of the 0.06 s before."""
    rises = []
    for n in range(len(levels)):
        best = 0.0
        for band in range(BANDS):
            now = _db(fmean(levels[k][band] for k in range(n, min(n + 3, len(levels)))))
            before = max((_db(levels[k][band]) for k in range(max(0, n - 6), n)), default=FLOOR)
            if now >= ONSET_LEAST:
                best = max(best, now - before)
        rises.append(best)
    apart = round(ONSET_APART * HOPS)
    found: list[int] = []
    for n in sorted(range(len(rises)), key=lambda n: (-rises[n], n)):
        if rises[n] < ONSET_DB:
            break
        if all(abs(n - other) >= apart for other in found):
            found.append(n)
    return tuple(n / HOPS for n in sorted(found))


def listen(film: Film) -> Heard:
    samples, said = heard(film, GRAPH.format(rate=RATE))
    levels = _levels(samples)
    silences = _silences(levels)
    edge = round(EDGE_SECONDS * HOPS)
    ends = [
        _db(fmean(sum(bands) for bands in part)) if part else FLOOR
        for part in (levels[:edge], levels[-edge:])
    ]
    loudness = _said(said, "I")
    if loudness is not None and loudness <= -70:
        loudness = None  # ebur128 says -70 if it heard nothing
    return Heard(
        integrated_lufs=loudness,
        loudness_range_lu=None if loudness is None else _said(said, "LRA"),
        true_peak_dbtp=_said(said, "Peak"),
        silences=silences,
        share_silent=round(sum(s.end - s.start for s in silences) * HOPS / len(levels), 3) if levels else 1.0,
        onsets=_onsets(levels),
        level_change_db=round(ends[0] - ends[1], 1),
    )


def accents(steps: Sequence[float], fps: float) -> list[float]:
    """When movement starts, stops or suddenly becomes much more or less.

    It compares 0.15 s with the 0.15 s before. Characters that change their pose seven times a second hold
    each picture that long, and every change of a pose would else look like a start.
    """
    wide = max(1, round(0.15 * fps))
    least = 0.5 * fmean(steps) if steps else 0.0  # so that a blink is no event in a film full of movement
    turns = []
    for n in range(1, len(steps)):
        before = fmean(steps[max(1, n - wide) : n] or [0.0])
        after = fmean(steps[n : n + wide])
        low, high = sorted((before, after))
        event = high >= MOVES and high >= STANDS_OUT * low and high - low >= least
        turns.append((high - low if event else 0.0, n))
    found: list[int] = []
    for size, n in sorted(turns, key=lambda turn: (-turn[0], turn[1])):
        if not size:
            break
        if all(abs(n - other) >= wide for other in found):
            found.append(n)
    return [n / fps for n in sorted(found)]


def together(
    onsets: Sequence[float], moves: Sequence[float], seconds: float
) -> tuple[float | None, float | None]:
    """The share of the sounds that land on a movement, and the share that would by chance."""
    if not onsets or seconds <= 0:
        return None, None
    hits = sum(any(abs(onset - move) <= NEAR for move in moves) for onset in onsets)
    covered, reached = 0.0, 0.0
    for move in moves:
        start, end = max(reached, move - NEAR), min(seconds, move + NEAR)
        covered += max(0.0, end - start)
        reached = max(reached, end)
    return round(hits / len(onsets), 3), round(covered / seconds, 3)
