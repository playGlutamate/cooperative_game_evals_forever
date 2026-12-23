"""Render a trailer's sound: `uv run --with numpy --with scipy python design/music/compose.py`.

`--film` picks one of the films in films.py.
"""

import argparse
import json
import subprocess
from pathlib import Path

import sfx
import song
from films import FILMS
from mix import loudness, master, peaks, write_wav
from synth import Audio

HERE = Path(__file__).resolve().parent


def timeline(path: Path) -> dict[str, list[dict[str, str | float]]]:
    done = subprocess.run(["node", str(path)], capture_output=True, text=True, check=True)
    return dict(json.loads(done.stdout))


def save(name: str, audio: Audio) -> None:
    path = HERE / "out" / name
    write_wav(path, audio)
    peak = peaks(audio).max()
    print(f"{path.relative_to(HERE)}: {len(audio)} samples, {loudness(audio):.1f} LUFS, peak {peak:.3f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--film", choices=FILMS, default="trailer")
    name = parser.parse_args().film
    film = FILMS[name]
    plan = timeline(film.timeline)
    if plan["BPM"] != 128:
        raise ValueError(f"The songs are written for 128 BPM, the timeline says {plan['BPM']}")
    music = song.render([(str(s["id"]), float(s["bars"])) for s in plan["SCENES"]], film.score)
    cues = json.loads(film.cues.read_text())
    bright = film.score.bright
    effects, bed = sfx.place(cues, len(music), bright=bright)
    save(film.theme, master(music, bright=bright))
    save(f"{name}.wav", master(music * bed[:, None] + effects, bright=bright))


if __name__ == "__main__":
    main()
