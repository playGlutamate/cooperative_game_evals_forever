"""The theme: F minor, 128 BPM, 16 bars. One function per scene of the trailer.

The hook is a neighbour-note figure that leans, returns and drops a sixth (Ab G Ab, down to C). Its second bar
ends on G, the leading note of Ab major, so the last hit of the film on Ab is where the tune has wanted to go
all along.
"""

from dataclasses import dataclass, field

import numpy as np
from drums import blip, boom, clap, crash, hat, kick, riser, snare, tom
from scipy import ndimage
from synth import (
    SR,
    Audio,
    add,
    adsr,
    clock,
    decay,
    highpass,
    hz,
    lowpass,
    ping_pong,
    pulse,
    reverb,
    samples,
    saw,
    stereo,
    supersaw,
    sweep,
)

BEAT = 60 / 128
STEP = BEAT / 4
BAR = 4 * BEAT
BARS = 16
LENGTH = samples(BARS * BAR)

Note = tuple[int, int, int]
"""(step in sixteenths, midi pitch, length in sixteenths)"""

THEME: list[Note] = [
    *[(0, 80, 2), (2, 79, 1), (3, 80, 3), (6, 72, 2), (8, 77, 3), (11, 75, 1), (12, 77, 4)],
    *[(16, 75, 2), (18, 73, 1), (19, 75, 3), (22, 68, 2), (24, 70, 2), (26, 72, 2), (28, 79, 4)],
]
CHORDS = {
    "Fm": (53, 56, 60, 65),
    "Db": (53, 56, 61, 65),
    "Ab": (51, 56, 60, 63),
    "Eb": (51, 55, 58, 63),
    "Bbm": (53, 58, 61, 65),
    "Csus": (55, 60, 65, 67),
    "C": (55, 60, 64, 67),
}
ROOTS = {"Fm": 29, "Db": 37, "Ab": 32, "Eb": 39, "Bbm": 34, "Csus": 36, "C": 36}
LOOP = ("Fm", "Db", "Ab", "Eb")
"""Half a bar each, under THEME."""


@dataclass
class Tracks:
    """One stereo buffer per instrument, plus the kick times that drive the sidechain."""

    buses: dict[str, Audio] = field(default_factory=dict)
    kicks: list[float] = field(default_factory=list)

    def bus(self, name: str) -> Audio:
        return self.buses.setdefault(name, np.zeros((LENGTH, 2)))

    def put(self, name: str, sound: Audio, bar: float, step: float = 0, gain: float = 1.0) -> None:
        add(self.bus(name), sound, bar * BAR + step * STEP, gain)

    def kick(self, bar: int, steps: list[int], gain: float = 1.0) -> None:
        for step in steps:
            self.put("kick", kick(), bar, step, gain)
            self.kicks.append(bar * BAR + step * STEP)


def stab(chord: str, steps: float, *, cutoff: float = 6500, octave: int = 0, cents: float = 16) -> Audio:
    seconds = steps * STEP
    voices = [supersaw(hz(n + octave), seconds, cents=cents, seed=n) for n in CHORDS[chord]]
    env = adsr(seconds, 0.003, 0.25, 0.65, min(0.04, seconds / 3))
    curve = cutoff * (0.45 + 0.55 * np.exp(-clock(seconds) / 0.16))
    return sweep(np.sum(voices, axis=0), curve, steps=5) * env[:, None] * 0.5


def pad(chord: str, steps: float, start: float, end: float, *, attack: float = 0.12) -> Audio:
    seconds = steps * STEP
    pitches = [n + octave for n in CHORDS[chord] for octave in (0, 12)]
    voices = [supersaw(hz(n), seconds, cents=22, seed=100 + n) for n in pitches]
    curve = start * (end / start) ** (clock(seconds) / seconds)
    return sweep(np.sum(voices, axis=0), curve) * adsr(seconds, attack, 1, 1, 0.09)[:, None] * 0.3


def lead(midi: int, steps: float, *, cutoff: float = 9000) -> Audio:
    seconds = steps * STEP * 0.96
    body = supersaw(hz(midi), seconds, cents=13, seed=midi) + 0.5 * supersaw(hz(midi - 12), seconds, cents=8)
    chip = stereo(pulse(hz(midi), seconds, 0.25))
    env = adsr(seconds, 0.002, 0.2, 0.75, min(0.03, seconds / 3))
    return (lowpass(body, cutoff) + 0.35 * chip) * env[:, None]


def bell(midi: float, seconds: float) -> Audio:
    t = clock(seconds)
    ring = np.sin(2 * np.pi * hz(midi) * t + 1.6 * np.exp(-t / 0.12) * np.sin(2 * np.pi * hz(midi) * 3 * t))
    return stereo(ring * decay(seconds, seconds / 3, 0.002))


def bass(midi: int, steps: float, *, cutoff: float = 1400) -> Audio:
    """The gritty mid layer. The sine underneath lives on its own bus."""
    seconds = steps * STEP * 0.94
    freq = hz(midi + 12)
    t = clock(seconds)
    raw = saw(t * freq, freq / SR) + saw(t * freq * 1.004 + 0.3, freq / SR)
    curve = cutoff * (0.25 + 0.75 * np.exp(-t / 0.09))
    body = sweep(raw[:, None], curve, resonance=0.6, steps=5)[:, 0]
    return stereo(highpass(np.tanh(1.6 * body), 90) * adsr(seconds, 0.002, 0.2, 0.7, 0.012))


def sub(midi: int, steps: float) -> Audio:
    seconds = steps * STEP
    tone = np.sin(2 * np.pi * hz(midi) * clock(seconds))
    return stereo(np.tanh(1.3 * tone) * adsr(seconds, 0.004, 1, 1, 0.012))


def groove(tr: Tracks, bar: int, *, power: float = 1.0) -> None:
    tr.kick(bar, [0, 4, 8, 12], power)
    for step in (4, 12):
        tr.put("snare", clap(), bar, step, 0.55 * power)
        tr.put("snare", snare(), bar, step, 0.6 * power)
    for step in range(16):
        tr.put("hats", hat(), bar, step, (0.32, 0.16, 0.24, 0.18)[step % 4] * power)
    for step in (2, 6, 10, 14):
        tr.put("hats", hat(0.16, 0.06), bar, step, 0.42 * power)


def harmony(tr: Tracks, bar: int, chords: tuple[str, ...], *, cutoff: float, power: float = 1.0) -> None:
    """Half a bar per chord: off-beat bass, a held sub and syncopated stabs."""
    for i, chord in enumerate(chords):
        root = ROOTS[chord]
        tr.put("sub", sub(root, 8), bar, i * 8, 0.8 * power)
        for step in range(8):
            octave = 12 if step in (3, 7) else 0
            tr.put("bass", bass(root + octave, 1), bar, i * 8 + step, 0.6 * power)
        for step, length in ((0, 3), (3, 3), (6, 2)):
            tr.put("chords", stab(chord, length, cutoff=cutoff), bar, i * 8 + step, 0.55 * power)


def roll(tr: Tracks, bar: int, hits: list[float], start: float, end: float) -> None:
    for i, step in enumerate(hits):
        level = start + (end - start) * (i / (len(hits) - 1)) ** 1.5
        tr.put("snare", snare(0.16, seed=20 + i % 4), bar, step, level)


def hook(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(), bar, 0, 0.8)
    tr.put("fx", crash(), bar, 0, 0.5)
    tr.kick(bar, [0, 4, 8, 12])
    tr.kick(bar + 1, [0, 4, 8, 10, 12, 13, 14])
    harmony(tr, bar, ("Fm", "Fm"), cutoff=5000, power=0.95)
    harmony(tr, bar + 1, ("Db", "Eb"), cutoff=7500, power=0.95)
    for step in (4, 12):
        tr.put("snare", snare(), bar, step, 0.65)
    for step, pitch, length in [*THEME[:4], *[(s + 8, p, n) for s, p, n in THEME[:3]]]:
        tr.put("lead", lead(pitch, length, cutoff=6000), bar, step, 0.34)
        tr.put("chip", blip(pitch + 12, length * STEP), bar, step, 0.3)
    roll(tr, bar + 1, [4, 6, 8, 9, 10, 11, 12, 12.5, 13, 13.5, 14, 14.5], 0.25, 0.5)
    tr.put("snare", snare(), bar + 1, 4, 0.65)
    for step, pitch, length in THEME[4:7]:
        tr.put("lead", lead(pitch, length, cutoff=6000), bar + 1, step - 8, 0.34)
    for i, pitch in enumerate((65, 68, 72, 77, 80, 84, 89, 92)):
        tr.put("chip", blip(pitch, STEP * 2), bar + 1, i * 2, 0.4)
    tr.put("fx", riser(BAR * 1.5 - STEP), bar, 8, 0.3)


def play(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(), bar, 0, 0.6)
    tr.put("fx", crash(), bar, 0, 0.5)
    for i in range(2):
        groove(tr, bar + i, power=0.95)
        harmony(tr, bar + i, LOOP[i * 2 : i * 2 + 2], cutoff=6500, power=0.9)
    for step, pitch, length in THEME:
        tr.put("lead", lead(pitch, length), bar, step, 0.42)
        tr.put("chip", blip(pitch + 12, length * STEP, 0.125), bar, step, 0.16)


def multiview(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(midi=ROOTS["Db"]), bar, 0, 0.6)
    tr.put("fx", crash(3), bar, 0, 0.45)
    for i, chord in enumerate(("Db", "Eb")):
        tr.put("pad", pad(chord, 16, 1400 * 1.8**i, 3500 * 1.8**i), bar + i, 0, 0.75)
        tr.put("sub", sub(ROOTS[chord], 15), bar + i, 0, 0.55)
        tr.kick(bar + i, [0, 10], 0.75)
        tr.put("snare", clap(), bar + i, 8, 0.5)
        tr.put("snare", snare(), bar + i, 8, 0.35)
        shape = [CHORDS[chord][n] + 24 for n in (0, 2, 1, 3, 2, 1, 3, 2)]
        for step in range(16):
            accent = 0.08 * (step % 4 == 0)
            tr.put("arp", blip(shape[step % 8], STEP * 1.5, 0.125), bar + i, step, 0.2 + accent)
            tr.put("hats", hat(), bar + i, step, 0.1 + 0.1 * (step % 4 == 2))
    # The hook at half speed, floating over a lydian chord and then stepping down.
    for step, pitch, length in ((0, 80, 4), (4, 79, 2), (6, 80, 6), (12, 72, 4)):
        tr.put("bell", bell(pitch, length * STEP * 2.4), bar, step, 0.5)
    for step, pitch, length in ((0, 79, 4), (4, 77, 2), (6, 79, 6), (12, 70, 4)):
        tr.put("bell", bell(pitch, length * STEP * 2.4), bar + 1, step, 0.5)

    last = bar + 2
    for i, chord in enumerate(("Bbm", "Bbm", "Csus", "C")):
        tr.put("pad", pad(chord, 4, 3000 * 1.3**i, 3900 * 1.3**i, attack=0.01), last, i * 4, 0.75)
        tr.put("sub", sub(ROOTS[chord], 4 if i < 3 else 3), last, i * 4, 0.6)
        for step in range(4 if i < 3 else 3):
            pitch = CHORDS[chord][(0, 2, 1, 3)[step]] + 24
            tr.put("arp", blip(pitch, STEP * 1.5, 0.25), last, i * 4 + step, 0.28)
    for i, pitch in enumerate((77, 82, 79, 84)):
        tr.put("lead", lead(pitch, 4 if i < 3 else 3, cutoff=5000), last, i * 4, 0.22 + 0.04 * i)
    tr.kick(last, [0, 4, 8, 10, 12, 13, 14], 0.8)
    roll(tr, last, [0, 2, 4, 6, 8, 9, 10, 11, 12, 12.5, 13, 13.5, 14, 14.5], 0.2, 0.7)
    tr.put("fx", riser(BAR - STEP), last, 0, 0.45)


OSTINATO = (77, 72, 73, 72, 77, 72, 68, 72)
"""C against Db: the semitone that makes the countdown itch."""


def multiplayer(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(), bar, 0, 0.9)
    tr.put("fx", crash(), bar, 0, 0.4)
    for i in range(4):
        now = bar + i
        thin = i == 3
        heat = (0.7, 0.85, 1.0, 0.7)[i]
        root = (29, 29, 39, 32)[i]
        for step in range(16):
            # Four players, four places in the stereo field, joining one beat at a time.
            if i or step // 4 >= step % 4:
                pan = (-0.7, 0.7, -0.3, 0.3)[step % 4]
                tone = blip(OSTINATO[step % 8] - 12 * (step % 4 == 0), STEP * 1.2, (0.5, 0.25)[step % 2])
                tr.put("arp", stereo(tone, pan), now, step, 0.3 * heat)
        for step in range(0, 16, 2):
            level = (0.75 if step in (0, 6, 12) else 0.45) * (0.5 if thin else 1)
            tr.put("bass", bass(root, 1.6, cutoff=700 + 900 * i), now, step, level)
        tr.put("sub", sub(root, 14), now, 0, 0.45 if thin else 0.7)
    for i, chord in enumerate(("Fm", "Db", "Eb")):
        tr.put("pad", pad(chord, 16, 900 * 1.7**i, 1600 * 1.7**i, attack=0.05), bar + i, 0, 0.6 + 0.1 * i)
    tr.put("pad", pad("Ab", 16, 900, 3500, attack=0.05), bar + 3, 0, 0.4)

    tr.kick(bar, [0, 6, 10])
    tr.kick(bar + 1, [0, 6, 8, 10, 14])
    tr.kick(bar + 2, [0, 4, 8, 12])
    tr.kick(bar + 3, [0], 0.9)
    for i in range(3):
        tr.put("snare", snare(), bar + i, 8, 0.8)
        tr.put("snare", clap(), bar + i, 8, 0.6)
        for step, pitch in ((3, 41), (11, 36), (13, 41), (14, 44), (15, 36)):
            tr.put("toms", tom(pitch), bar + i, step, 0.4 + 0.1 * i)
        for step in range(0, 16, 2 if i < 2 else 1):
            tr.put("hats", hat(), bar + i, step, 0.18 + 0.06 * i)
    roll(tr, bar + 2, [12, 13, 14, 14.5, 15, 15.5], 0.35, 0.7)
    tr.put("fx", riser(BAR), bar + 2, 0, 0.3)


def holes(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(midi=ROOTS["Db"]), bar, 0, 0.7)
    tr.put("fx", crash(), bar, 0, 0.35)
    tr.put("pad", pad("Db", 16, 2600, 700, attack=0.03), bar, 0, 0.6)
    tr.put("sub", sub(ROOTS["Db"], 6), bar, 0, 0.5)
    for step, pitch, length in THEME[:4]:
        tr.put("bell", bell(pitch, length * STEP * 3), bar, step, 0.55)

    up = bar + 1
    for step in range(15):
        chord = "Eb" if step >= 8 else "Db"
        level = 0.25 + 0.4 * step / 14
        tr.put("chords", stab(chord, 1, cutoff=900 * 1.17**step), up, step, level)
    for i, pitch in enumerate((68, 70, 72, 75, 77, 79, 80)):
        tr.put("chip", blip(pitch, STEP * 2), up, i * 2, 0.25 + 0.05 * i)
    tr.kick(up, [0, 4, 8, 10, 12, 13, 14], 0.85)
    roll(tr, up, [0, 2, 4, 6, 8, 9, 10, 11, 12, 12.5, 13, 13.5, 14, 14.5], 0.25, 0.85)
    tr.put("fx", riser(BAR - STEP), up, 0, 0.6)


def finale(tr: Tracks, bar: int) -> None:
    tr.put("fx", boom(), bar, 0, 1.0)
    for i in range(2):
        tr.put("fx", crash(), bar + i, 0, 0.6)
        groove(tr, bar + i, power=1.1)
        harmony(tr, bar + i, LOOP[i * 2 : i * 2 + 2], cutoff=9000, power=1.1)
        for half, chord in enumerate(LOOP[i * 2 : i * 2 + 2]):
            tr.put("pad", pad(chord, 8, 6000, 9000, attack=0.004), bar + i, half * 8, 0.5)
            for step in range(8):
                pitch = CHORDS[chord][(0, 2, 3, 1)[step % 4]] + 24
                tr.put("arp", blip(pitch, STEP, 0.125), bar + i, half * 8 + step, 0.2)
    for step, pitch, length in THEME:
        tr.put("lead", lead(pitch, length, cutoff=12_000), bar, step, 0.55)
        tr.put("lead", lead(pitch + 12, length, cutoff=12_000), bar, step, 0.16)
        tr.put("chip", blip(pitch + 12, length * STEP, 0.25), bar, step, 0.22)
    tr.kick(bar + 1, [14])
    for step, pitch in ((12, 48), (13, 44), (14, 41), (15, 36)):
        tr.put("toms", tom(pitch), bar + 1, step, 0.8)
    roll(tr, bar + 1, [12, 13, 14, 14.5, 15, 15.5], 0.4, 0.8)

    end = bar + 2
    tr.kick(end, [0], 1.2)
    tr.put("fx", boom(1.75, ROOTS["Ab"]), end, 0, 1.0)
    tr.put("fx", crash(1.75), end, 0, 0.8)
    tr.put("snare", snare(), end, 0, 0.9)
    seconds = 1.7
    ring = np.exp(-clock(seconds) / 0.55)[:, None]
    tr.put("final", stab("Ab", seconds / STEP, cutoff=11_000) * ring, end, 0, 1.2)
    tr.put("final", lead(80, seconds / STEP / 0.96)[: samples(seconds)] * ring, end, 0, 0.55)
    tr.put("final", sub(32, seconds / STEP) * ring, end, 0, 0.8)


SCENES = {
    "hook": (hook, 2),
    "play": (play, 2),
    "multiview": (multiview, 3),
    "multiplayer": (multiplayer, 4),
    "holes": (holes, 2),
    "finale": (finale, 3),
}

LEVELS = {
    "kick": 0.72,
    "snare": 0.7,
    "toms": 0.6,
    "hats": 0.75,
    "sub": 0.19,
    "bass": 0.42,
    "chords": 0.75,
    "pad": 0.62,
    "lead": 0.95,
    "chip": 0.7,
    "arp": 0.75,
    "bell": 0.4,
    "fx": 0.48,
    "final": 0.75,
}
DUCK = {
    "sub": 0.85,
    "bass": 0.7,
    "chords": 0.65,
    "pad": 0.6,
    "lead": 0.25,
    "arp": 0.35,
    "chip": 0.2,
    "bell": 0.2,
}
ROOM = {"snare": 0.22, "toms": 0.3, "chords": 0.18, "pad": 0.3, "lead": 0.24, "chip": 0.15, "arp": 0.25}
ROOM |= {"bell": 0.5, "fx": 0.2, "final": 0.5}
ECHO = {"lead": 0.35, "chip": 0.35, "arp": 0.45, "bell": 0.5}
RIDE_DB = (1, 0.5, 1.2, 1.2, 0, 0, -1, 1, 1, 0.5, 0, 0, -1.5, 1, 1, 0.5)
"""One fader move per bar, so that every build stays under the drop it leads to."""
BREATHS = (2, 13)
"""Bars that a drop lands on. The sixteenth before each is silent, tails included."""


def sidechain(kicks: list[float], release: float = 0.24) -> Audio:
    """1 where the kick hits, easing to 0. Multiply by a depth to duck."""
    curve = np.zeros(LENGTH)
    shape = np.clip(1 - clock(release) / release, 0, 1) ** 1.6
    for time in kicks:
        at = samples(time)
        end = min(LENGTH, at + len(shape))
        curve[at:end] = np.maximum(curve[at:end], shape[: end - at])
    return np.asarray(np.convolve(curve, np.hanning(97) / np.hanning(97).sum(), mode="same"))


def render(scenes: list[tuple[str, int]]) -> Audio:
    """`scenes` is (id, bars) in film order."""
    if scenes != [(name, bars) for name, (_, bars) in SCENES.items()]:
        raise ValueError(f"The timeline changed to {scenes}. Rearrange SCENES in song.py to match.")
    tracks, bar = Tracks(), 0
    for compose, bars in SCENES.values():
        compose(tracks, bar)
        bar += bars

    pump = sidechain(tracks.kicks)[:, None]
    dry, room, echo = (np.zeros((LENGTH, 2)) for _ in range(3))
    for name, audio in tracks.buses.items():
        audio = audio * LEVELS[name] * (1 - DUCK.get(name, 0) * pump)
        if name in {"chords", "pad", "arp", "lead", "chip"}:
            audio = highpass(audio, 180)
        dry += audio
        room += ROOM.get(name, 0) * audio
        echo += ECHO.get(name, 0) * audio
    mix = dry + (reverb(room, 1.9) + 0.8 * ping_pong(echo, 3 * STEP)) * (1 - 0.5 * pump)

    gate = np.ones(LENGTH)
    for drop in BREATHS:
        gate[samples(drop * BAR - STEP) : samples(drop * BAR)] = 0
    # Fade out before each breath and snap back on the drop.
    ramp = samples(0.006)
    for drop in BREATHS:
        at = samples(drop * BAR - STEP)
        gate[at - ramp : at] = np.linspace(1, 0, ramp)
    ride = np.repeat(10 ** (np.array(RIDE_DB) / 20), samples(BAR))
    ride = ndimage.uniform_filter1d(ride, samples(0.01))
    return mix * (gate * ride)[:, None]
