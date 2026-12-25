"""Reads a film with ffmpeg and ffprobe: what the file says about itself, its pictures and its sound."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from PIL import Image

from playtester.errors import InfraError, PlaytesterError
from playtester.programs import startable

MOST_FPS = 30.0  # we look at no more pictures than this for each second
UNKNOWN_FPS = 30.0
# Ours may be an ordinary film only: a playlist in disguise could make ffmpeg open addresses or other files.
LOCAL_ONLY = ("-protocol_whitelist", "file,pipe")
PROBE_SECONDS = 120.0


@dataclass(frozen=True, slots=True)
class SoundTrack:
    codec: str
    channels: int
    sample_rate: int


@dataclass(frozen=True, slots=True)
class Film:
    """What we know of a file before we look at a picture. Open it with `open_film`."""

    path: Path
    bytes: int
    sha256: str
    width: int
    height: int
    seconds: float
    fps: float
    frames: int
    codec: str
    pixel_format: str
    sound: SoundTrack | None

    @property
    def looks(self) -> float:
        """How many pictures of a second we look at."""
        return min(self.fps, MOST_FPS)

    def fitted(self, longest: int) -> tuple[int, int]:
        """The size of its pictures if the longer side is at most `longest`."""
        shrink = min(1.0, longest / max(self.width, self.height))
        return max(1, round(self.width * shrink)), max(1, round(self.height * shrink))


def _program(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        fix = "install ffmpeg, which brings ffprobe too: https://ffmpeg.org/download.html"
        raise PlaytesterError(f"the program {name} is missing, and films are read with it", fix)
    return found


def _source(path: Path) -> str:
    # The prefix keeps a colon or a dash in a file's name from meaning something.
    return f"file:{path.resolve()}"


def _number(value: object) -> float:
    try:
        return float(Fraction(str(value)))
    except (ValueError, ZeroDivisionError):
        return 0.0


def _turned(stream: dict[str, object]) -> bool:
    """Whether the film lies on its side in the file, as a phone writes it."""
    data = stream.get("side_data_list")
    turns = [_number(entry.get("rotation")) for entry in data] if isinstance(data, list) else []
    return any(round(turn) % 180 == 90 for turn in turns)


def open_film(path: Path) -> Film:
    if not path.is_file():
        raise PlaytesterError(f"there is no file {path}")
    command = [_program("ffprobe"), "-v", "error", *LOCAL_ONLY, "-count_packets", "-show_streams",
               "-show_format", "-of", "json", _source(path)]  # fmt: skip
    try:
        done = subprocess.run(startable(command), capture_output=True, timeout=PROBE_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise InfraError(f"ffprobe did not finish reading {path.name}") from error
    said = json.loads(done.stdout or b"{}") if done.returncode == 0 else {}
    streams = said.get("streams", [])
    # The cover of a song is a picture too, and no film.
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)  # fmt: skip
    if video is None or not video.get("width"):
        reason = done.stderr.decode(errors="replace").strip().splitlines()
        raise PlaytesterError(
            f"{path.name} is not a film that ffmpeg can read" + (f": {reason[-1]}" if reason else "")
        )
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    # A browser writes films that do not say how long they are, or how many pictures they have in a second.
    fps = _number(video.get("avg_frame_rate")) or UNKNOWN_FPS
    frames = int(video.get("nb_read_packets", 0))
    seconds = _number(said.get("format", {}).get("duration")) or frames / fps
    width, height = int(video["width"]), int(video["height"])
    if _turned(video):
        width, height = height, width
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    return Film(
        path=path,
        bytes=path.stat().st_size,
        sha256=digest,
        width=width,
        height=height,
        seconds=round(seconds, 3),
        fps=round(fps, 3),
        frames=frames,
        codec=str(video.get("codec_name", "")),
        pixel_format=str(video.get("pix_fmt", "")),
        sound=SoundTrack(
            str(audio.get("codec_name", "")), int(audio["channels"]), int(audio["sample_rate"])
        ) if audio else None,
    )  # fmt: skip


def _pictures(film: Film, size: tuple[int, int], only: str, most: int = 0) -> Iterator[Image.Image]:
    """`only` is a filter that picks some of them, and `most` how many it lets through. 0 is all."""
    width, height = size
    steps = [
        f"fps={film.looks}:start_time=0",
        *([only] if only else []),
        f"scale={width}:{height}:flags=area",
    ]
    stop = ["-frames:v", str(most)] if most else []
    command = [_program("ffmpeg"), "-v", "error", "-nostdin", *LOCAL_ONLY, "-i", _source(film.path),
               "-map", "0:V:0", "-vf", ",".join(steps), "-fps_mode", "passthrough", *stop,
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]  # fmt: skip
    length = 3 * width * height
    with tempfile.TemporaryFile() as complaints:
        process = subprocess.Popen(startable(command), stdout=subprocess.PIPE, stderr=complaints)
        assert process.stdout is not None
        try:
            while len(data := process.stdout.read(length)) == length:
                yield Image.frombytes("RGB", size, data)
            if process.wait():
                complaints.seek(0)
                last = complaints.read().decode(errors="replace").strip().splitlines()[-1:]
                raise PlaytesterError(f"ffmpeg cannot read the pictures of {film.path.name}: {''.join(last)}")
        finally:
            # Also when nobody wants the rest.
            process.kill()
            process.stdout.close()
            process.wait()


def pictures(film: Film, longest: int) -> Iterator[Image.Image]:
    """Every picture that we look at. The one with the number `n` is shown at `n / film.looks` seconds."""
    return _pictures(film, film.fitted(longest), "")


def pictures_at(film: Film, numbers: Sequence[int], size: tuple[int, int]) -> Iterator[Image.Image]:
    """The pictures with these numbers, in the order of the film."""
    wanted = sorted(set(numbers))
    # The sound is often a little longer than the pictures. A player then holds the last one, and so do we.
    chosen = "+".join(f"eq(n\\,{number})" for number in wanted)
    held = f"tpad=stop_mode=clone:stop={wanted[-1] + 1 if wanted else 0}"
    return _pictures(film, size, f"{held},select={chosen}", most=len(wanted)) if wanted else iter(())


def heard(film: Film, graph: str) -> tuple[bytes, str]:
    """What a graph of audio filters makes of the sound, as 16-bit samples, and what the filters say."""
    command = [_program("ffmpeg"), "-hide_banner", "-nostats", "-nostdin", *LOCAL_ONLY,
               "-i", _source(film.path),
               "-filter_complex", f"[0:a:0]{graph}[out]", "-map", "[out]", "-f", "s16le", "-"]  # fmt: skip
    done = subprocess.run(
        startable(command), capture_output=True, env={**os.environ, "AV_LOG_FORCE_NOCOLOR": "1"}
    )
    said = done.stderr.decode(errors="replace")
    if done.returncode:
        raise PlaytesterError(
            f"ffmpeg cannot read the sound of {film.path.name}: {said.strip().splitlines()[-1]}"
        )
    return done.stdout, said
