"""Everything that code can say about a film, in one call."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from playtester.films import sheets as contact_sheets
from playtester.films.facts import Facts, File, Sound, Video
from playtester.films.media import open_film, pictures
from playtester.films.picture import LONGEST, Box, look
from playtester.films.sound import accents, listen, together

PER_SHEET = 24
SHEET_PIXELS = 1568


def measure(path: Path, *, covered: Sequence[Box] = (), sheets: Path | None = None) -> Facts:
    """`covered` are the parts of the picture that something will lie on top of. `sheets` is a folder for
    contact sheets."""
    film = open_film(path)
    seen = look(pictures(film, LONGEST), film.looks, film.seconds, covered)
    loop, sound = seen.loop, None
    if film.sound:
        heard = listen(film)
        on_movement, by_chance = together(heard.onsets, accents(seen.steps, film.looks), film.seconds)
        loop = replace(loop, level_change_db=heard.level_change_db)
        sound = Sound(
            codec=film.sound.codec,
            channels=film.sound.channels,
            sample_rate=film.sound.sample_rate,
            integrated_lufs=heard.integrated_lufs,
            loudness_range_lu=heard.loudness_range_lu,
            true_peak_dbtp=heard.true_peak_dbtp,
            silences=heard.silences,
            share_silent=heard.share_silent,
            onsets=heard.onsets,
            on_movement=on_movement,
            by_chance=by_chance,
        )
    return Facts(
        file=File(path.name, film.bytes, film.sha256),
        video=Video(
            film.width, film.height, film.seconds, film.fps, film.frames, film.codec, film.pixel_format
        ),
        motion=seen.motion,
        timeline=seen.timeline,
        cuts=seen.cuts,
        loop=loop,
        sound=sound,
        covered=seen.covered,
        sheets=contact_sheets.write(path, sheets, per_sheet=PER_SHEET, longest=SHEET_PIXELS)
        if sheets
        else (),
    )
