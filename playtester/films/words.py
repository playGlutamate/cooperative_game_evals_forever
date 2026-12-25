"""The facts of a film in a few lines, for a person at a terminal."""

from __future__ import annotations

from collections.abc import Sequence

from playtester.films.facts import Facts, Loop, Sound, Span

MOST = 8  # of a kind on one line


def _some(items: Sequence[str]) -> str:
    more = f" and {len(items) - MOST} more" if len(items) > MOST else ""
    return ", ".join(items[:MOST]) + more


def _spans(spans: Sequence[Span]) -> str:
    return _some([f"{span.start:.2f} to {span.end:.2f} s" for span in spans])


def _seconds(value: float | None) -> str:
    return "never" if value is None else f"{value:.2f} s"


def _loop(loop: Loop) -> str:
    share = f"{loop.changes:.1%} of the picture changes from the last to the first"
    ratio = "" if loop.ratio is None else f", {loop.ratio:g} times a usual step"
    level = "" if loop.level_change_db is None else f". The sound changes by {loop.level_change_db:+.1f} dB"
    return share + ratio + level


def _sound(sound: Sound) -> list[str]:
    loud = "no loudness" if sound.integrated_lufs is None else f"{sound.integrated_lufs:g} LUFS"
    peak = "silent" if sound.true_peak_dbtp is None else f"true peak {sound.true_peak_dbtp:g} dBTP"
    lines = [f"sound     {loud}, {peak}, {sound.codec}"]
    if sound.silences:
        lines.append(f"silent    {_spans(sound.silences)}")
    if sound.on_movement is not None and sound.by_chance is not None:
        lines.append(f"sounds    {len(sound.onsets)} begin, {sound.on_movement:.0%} of them as movement "
                     f"starts, stops or jumps (by chance {sound.by_chance:.0%})")  # fmt: skip
    return lines


def overview(facts: Facts) -> str:
    video, motion = facts.video, facts.motion
    lines = [
        f"{facts.file.name}: {video.width} x {video.height}, {video.seconds:.2f} s, "
        f"{video.fps:g} pictures a second, {video.codec}, {facts.file.bytes / 1e6:.1f} MB",
        f"moves     from {_seconds(motion.first_movement_at)}, much of the picture from "
        f"{_seconds(motion.first_big_movement_at)}",
        f"still     {_spans(motion.still) or 'never for half a second'}",
        f"cuts      {_some([f'{cut.at:.2f} s' for cut in facts.cuts]) or 'none found'}",
        f"loop      {_loop(facts.loop)}",
        *(_sound(facts.sound) if facts.sound else ["sound     none in the file"]),
    ]
    for area in facts.covered:
        shares = [
            f"{value:.0%} of the {what}"
            for value, what in ((area.share_of_movement, "movement"), (area.share_of_detail, "detail"))
            if value is not None
        ]
        lines.append(
            f"covered   {area.name}: {area.share_of_picture:.0%} of the picture, " + ", ".join(shares)
        )
    return "\n".join([*lines, "", facts.does_not_tell["all"]])
