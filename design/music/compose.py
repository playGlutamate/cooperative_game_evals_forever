"""Render the trailer's sound: `uv run --with numpy --with scipy python design/music/compose.py`."""

import json
import subprocess
from pathlib import Path

import sfx
import song
from mix import loudness, master, peaks, write_wav
from synth import Audio

HERE = Path(__file__).resolve().parent
TIMELINE = HERE.parent / "video" / "src" / "timeline.js"


def timeline() -> dict[str, list[dict[str, str | float]]]:
    done = subprocess.run(["node", str(TIMELINE)], capture_output=True, text=True, check=True)
    return dict(json.loads(done.stdout))


def save(name: str, audio: Audio) -> None:
    path = HERE / "out" / name
    write_wav(path, audio)
    peak = peaks(audio).max()
    print(f"{path.relative_to(HERE)}: {len(audio)} samples, {loudness(audio):.1f} LUFS, peak {peak:.3f}")


def main() -> None:
    plan = timeline()
    if plan["BPM"] != 128:
        raise ValueError(f"song.py is written for 128 BPM, the timeline says {plan['BPM']}")
    music = song.render([(str(s["id"]), float(s["bars"])) for s in plan["SCENES"]])
    cues = json.loads((HERE / "cues.json").read_text())
    effects, bed = sfx.place(cues, len(music))
    save("theme.wav", master(music))
    save("trailer.wav", master(music * bed[:, None] + effects))


if __name__ == "__main__":
    main()
