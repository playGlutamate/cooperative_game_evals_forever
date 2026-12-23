"""Measure the rendered WAVs, for when nobody can listen. Run it like compose.py. Exits 1 on a fault."""

import argparse
import json
import math
import sys
import wave
from pathlib import Path

import numpy as np
from films import FILMS, Film
from mix import TARGET_LUFS, loudness, peaks
from scipy import ndimage, signal
from song import BAR, BEAT, STEP
from synth import SR, Audio, highpass, lowpass, samples

HERE = Path(__file__).resolve().parent
BANDS = ((20, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000))
BANDS = (*BANDS, (8000, 16_000))


def read(path: Path) -> Audio:
    with wave.open(str(path)) as file:
        assert (file.getframerate(), file.getnchannels(), file.getsampwidth()) == (SR, 2, 3)
        raw = np.frombuffer(file.readframes(file.getnframes()), np.uint8).reshape(-1, 3)
    wide = np.zeros((len(raw), 4), np.uint8)
    wide[:, 1:] = raw
    return wide.view("<i4").reshape(-1, 2) / 2**31


def db(power: float) -> float:
    return float(10 * np.log10(max(power, 1e-14)))


def spectrum(x: Audio) -> list[float]:
    """Energy in each band, in dB relative to the whole."""
    freqs, power = signal.welch(x, SR, nperseg=8192, axis=0)
    power = power.sum(axis=1)
    return [db(power[(freqs >= a) & (freqs < b)].sum() / power.sum()) for a, b in BANDS]


def onset_error(x: Audio, time: float) -> float:
    """Milliseconds from `time` to a third of the way up the attack, above whatever was already sounding.

    Taken above 300 Hz, clear of the ripple of the bass, and above 2.5 kHz, clear of ringing notes.
    """
    at, reach = samples(time), samples(0.025)
    lead = max(0, at - reach)
    found = []
    for freq in (300, 2500):
        level = np.abs(highpass(x[max(0, lead - reach) : at + reach], freq)).max(axis=1)[
            -(at + reach - lead) :
        ]
        before = level[: at - lead].max() if at > lead else 0.0
        after = level[at - lead :]
        if after.max() > before:
            found.append(int(np.argmax(after > before + (after.max() - before) / 3)) / SR * 1000)
    return min(found, default=1000 * reach / SR)


def report(path: Path, film: Film, hits: list[float], tolerance: float) -> list[str]:
    """`tolerance` is how many milliseconds late a hit may be."""
    x, faults = read(path), []
    print(f"\n== {path.name}")
    peak, lufs = 20 * np.log10(peaks(x).max()), loudness(x)
    low = lowpass(x, 120, 4)
    mid, side = low.mean(axis=1), (low[:, 0] - low[:, 1]) / 2
    side_db = db((side**2).mean() / (mid**2).mean())
    dc = float(np.abs(x.mean(axis=0)).max())
    print(f"{lufs:.2f} LUFS, true peak {peak:.2f} dBTP, DC {dc:.1e}, side below 120 Hz {side_db:.0f} dB")
    wide = (x[:, 0] - x[:, 1]) / 2
    folded = np.repeat(x.mean(axis=1, keepdims=True), 2, axis=1)
    print(f"mono fold-down loses {loudness(x) - loudness(folded):.1f} LU")
    print(f"side/mid overall {db((wide**2).mean() / (x.mean(axis=1) ** 2).mean()):.1f} dB")
    print("band dB  " + " ".join(f"{a:>6}" for a, _ in BANDS))
    for name, (first, last) in film.parts.items():
        part = x[samples(first * BAR) : samples(last * BAR)]
        print(f"{name:8} " + " ".join(f"{v:6.1f}" for v in spectrum(part)))
    freqs, power = signal.welch(x.mean(axis=1), SR, nperseg=8192)
    bite = np.abs(highpass(lowpass(x, 5000), 2500)).max(axis=1)
    print(
        f"brightness: centroid {(freqs * power).sum() / power.sum():.0f} Hz, "
        f"2.5-5 kHz {db(power[(freqs > 2500) & (freqs < 5000)].sum() / power.sum()):.1f} dB of the whole "
        f"with peaks at {20 * np.log10(np.quantile(bite, 0.999)):.1f} dBFS, "
        f"above 8 kHz {db(power[freqs > 8000].sum() / power.sum()):.1f} dB"
    )
    phone = highpass(x, 300, 4)
    print(f"through a phone speaker (300 Hz up): {loudness(phone):.1f} LUFS")
    print("LUFS by beat")
    for bar in range(math.ceil(film.score.length / samples(BAR))):
        beats = []
        for beat in range(4):
            at = samples(bar * BAR + beat * BEAT)
            if at < film.score.length:  # A film may end on half a bar.
                beats.append(loudness(x[at : at + samples(BEAT)]))
        whole = loudness(x[samples(bar * BAR) : samples((bar + 1) * BAR)])
        print(f"  {bar + 1:2} {whole:6.1f} | " + " ".join(f"{v:6.1f}" for v in beats))
    errors = {time: onset_error(x, time) for time in hits}
    print("onset error ms " + ", ".join(f"{t:.3f}:{e:+.1f}" for t, e in errors.items()))

    faults += [f"onset at {t:.3f} is {e:+.1f} ms out" for t, e in errors.items() if abs(e) > tolerance]
    if len(x) != film.score.length:
        faults.append(f"{len(x)} samples, wanted {film.score.length}")
    if abs(lufs - TARGET_LUFS) > 0.5 or peak > -1.5:
        faults.append("loudness or peak off target")
    if dc > 1e-3 or side_db > -20:
        faults.append("DC offset or wide bass")
    if np.abs(x[-samples(0.005) :]).max() > 1e-3:
        faults.append("the tail is cut off")
    for bar in film.breaths:
        gap = x[samples(bar * BAR - STEP * 0.6) : samples(bar * BAR - 0.004)]
        print(f"breath before bar {bar}: {db((gap**2).mean()):.0f} dBFS")
    level = np.sqrt(ndimage.uniform_filter1d((x**2).mean(axis=1), samples(0.25)))
    for first, last in film.flows:
        part = level[samples((first + 0.1) * BAR) : samples((last - 0.1) * BAR)]
        dip = 20 * np.log10(part.min() / np.median(part))
        print(f"quietest quarter second of bars {first} to {last}: {dip:.1f} dB against the median")
        if dip < -6:
            faults.append(f"the groove stops between bars {first} and {last}")
    # A splice is a burst of 16 kHz+ far above its surroundings, away from the drums on the 1/32 grid.
    fizz = np.abs(highpass(x, 16_000, 6)).max(axis=1)
    usual = np.sqrt(np.maximum(ndimage.uniform_filter1d(fizz**2, samples(0.01)), 0)) + 1e-3
    spikes = np.flatnonzero(fizz > 8 * usual) / SR
    grid = np.round(spikes / (STEP / 2)) * STEP / 2
    stray = np.unique(spikes[np.abs(spikes - grid) > 0.004].round(2))
    print(f"bursts off the 1/32 grid, in seconds: {stray.tolist()}")
    return [f"{path.name}: {fault}" for fault in faults]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--film", choices=FILMS, default="trailer")
    name = parser.parse_args().film
    film = FILMS[name]
    cuts = [bar * BAR for bar in film.downbeats]
    beats = [bar * BAR + beat * BEAT for bar in film.steady for beat in range(4)]
    cues = json.loads(film.cues.read_text())
    marks = [c["time"] for c in cues if c["sound"] in {"fail", "miss", "passed", "slam"}]
    # Effects still ringing hide the start of the next hit: half a film frame for the music, one for the mix.
    faults = report(HERE / "out" / film.theme, film, sorted(cuts + beats), 500 / 60)
    faults += report(HERE / "out" / f"{name}.wav", film, sorted({*cuts, *beats, *marks}), 1000 / 60)
    print("\n" + ("\n".join(faults) or "no faults"))
    sys.exit(bool(faults))


if __name__ == "__main__":
    main()
