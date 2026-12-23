"""Sound effects, each a function of an optional pitch shift in semitones. cues.json says when they play.

They live in the same room as the song: wood, felt, warm chimes. Nothing is meant to make anyone jump.
"""

import wave
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
from drums import hat, thump, wood
from scipy import signal
from song import BEAT, CHORDS
from synth import (
    SR,
    Audio,
    add,
    adsr,
    bandpass,
    clock,
    decay,
    glide,
    highpass,
    hz,
    lowpass,
    noise,
    reverb,
    rng,
    samples,
    stereo,
    sweep,
)
from voices import chime, keys, mallet

GAME = Path(__file__).resolve().parents[2] / "playtest_environments/pl/playglutamate/dendrology_battle"
FIRST_SECOND = GAME / "derived_tasks/extract_audio/task/verifier/reference.wav"

Cue = dict[str, float | str]


def _canvas(seconds: float) -> Audio:
    return np.zeros((samples(seconds), 2))


def _ratio(pitch: float) -> float:
    return float(2 ** (pitch / 12))


def impact(pitch: float) -> Audio:
    """A felt mallet on a big drum, with a wooden edge so that a phone hears it too."""
    out = _canvas(1.2)
    add(out, thump(29 + pitch), 0, 1.0)
    add(out, wood(330 * _ratio(pitch), 0.14), 0, 0.6)
    return out + 0.2 * reverb(out, 0.8)


def arrive(pitch: float) -> Audio:
    """`impact` for a bright film: a felt mallet, kept small, under a warm bell."""
    out = _canvas(1.2)
    add(out, thump(32 + pitch, 0.6), 0, 0.5)
    add(out, mallet(68 + pitch, 0.5), 0, 0.3)
    add(out, chime(80 + pitch, 1.0), 0, 0.3)
    return out + 0.2 * reverb(out, 0.8)


def slam(pitch: float, *, bright: bool = False) -> Audio:
    """The logo landing: the same drum under a spread of chimes."""
    out = _canvas(1.6)
    add(out, arrive(pitch) if bright else impact(pitch), 0, 1.0)
    for i, note in enumerate((65, 72, 75, 80)):
        add(out, chime(note + pitch, 1.3), 0.03 * i, 0.22)
    return out


def hit(pitch: float) -> Audio:
    """A knock for a title or caption."""
    out = _canvas(0.4)
    add(out, thump(41 + pitch, 0.3), 0, 0.6)
    add(out, wood(480 * _ratio(pitch), 0.12), 0, 0.8)
    return out + 0.2 * reverb(out, 0.3)


def whoosh(pitch: float) -> Audio:
    """A breath of air that swells for 0.35 s, peaks on the cue and falls away."""
    seconds = 0.8
    t = clock(seconds)
    swell = np.where(t < 0.35, (t / 0.35) ** 2, np.exp(-(t - 0.35) / 0.12))
    air = sweep(noise(seconds, 31), _ratio(pitch) * (300 + 2200 * swell), steps=6)
    return highpass(air, 200) * (swell * np.clip((seconds - t) / 0.05, 0, 1))[:, None]


def rise(pitch: float, seconds: float = BEAT * 2) -> Audio:
    """A filter opening over `seconds`, with a low note leaning upwards inside it. Put a hit where it ends."""
    x = clock(seconds) / seconds
    env = x**1.5 * np.clip((1 - x) * seconds / 0.03, 0, 1)
    air = sweep(noise(seconds, 8), 200 * 18**x, resonance=0.8, steps=8)
    lean = (
        glide(hz(41 + pitch) * 2**x) + 0.5 * glide(hz(53 + pitch) * 2**x) + 0.3 * glide(hz(60 + pitch) * 2**x)
    )
    return (highpass(air, 150) + stereo(0.35 * lean)) * env[:, None]


def shutter(pitch: float) -> Audio:
    """An old camera: two soft clacks."""
    out = _canvas(0.16)
    clack = bandpass(noise(0.05, 36), 900, 4500) * decay(0.05, 0.009, 0.001)[:, None]
    add(out, clack + wood(1150 * _ratio(pitch), 0.05), 0, 0.8)
    add(out, clack + wood(860 * _ratio(pitch), 0.05), 0.055, 0.5)
    return out


def click(pitch: float) -> Audio:
    """A mouse button, down and up. The knock near 1.4 kHz is what a phone can play."""
    out = _canvas(0.12)
    add(out, wood(1400 * _ratio(pitch), 0.04), 0, 0.9)
    add(out, bandpass(noise(0.03, 32), 1200, 4500) * decay(0.03, 0.004, 0.0005)[:, None], 0, 0.8)
    add(out, wood(1750 * _ratio(pitch), 0.03), 0.055, 0.3)
    return out


def typing(pitch: float, seconds: float = 1.3) -> Audio:
    """Uneven keystrokes until `seconds` is up."""
    out, dice, at = _canvas(seconds + 0.12), rng(35), 0.0
    while at < seconds:
        key = wood(_ratio(pitch) * dice.uniform(750, 1250), 0.04)
        tap = bandpass(noise(0.04, int(dice.integers(1000))), 900, 4000) * decay(0.04, 0.005, 0.0005)[:, None]
        add(out, (0.6 * key + tap) * np.array([1, dice.uniform(0.6, 1)]), at, dice.uniform(0.5, 1))
        at += dice.uniform(0.05, 0.11)
    return out


def push(pitch: float) -> Audio:
    """A woolly shove."""
    out = _canvas(0.25)
    t = clock(0.18)
    nudge = glide(_ratio(pitch) * (150 + 130 * np.exp(-t / 0.02))) * decay(0.18, 0.045, 0.002)
    add(out, np.tanh(1.8 * nudge), 0, 0.8)
    add(out, bandpass(noise(0.2, 33), 400, 2000) * adsr(0.2, 0.012, 0.04, 0, 0.05)[:, None], 0, 0.7)
    return out


def pop(pitch: float) -> Audio:
    """A small bubble."""
    t = clock(0.1)
    return stereo(glide(_ratio(pitch) * (420 + 500 * t / 0.1)) * decay(0.1, 0.03, 0.002))


def pling(pitch: float) -> Audio:
    """A sheep safely in the pen: two warm notes, up a fourth."""
    out = _canvas(1.1)
    add(out, mallet(72 + pitch, 0.25), 0, 0.6)
    add(out, mallet(77 + pitch, 0.5) + chime(77 + pitch, 0.5), 0.08, 0.55)
    return out + 0.25 * reverb(out, 0.7)


def tick(pitch: float) -> Audio:
    """The move counter losing one."""
    out = _canvas(0.2)
    add(out, wood(1000 * _ratio(pitch)), 0, 1.0)
    return out + 0.15 * reverb(out, 0.25)


def heartbeat(pitch: float) -> Audio:
    """Lub-dub, with enough low middle to survive a phone speaker."""
    out = _canvas(0.4)
    for at, gain in ((0, 1.0), (0.13, 0.7)):
        t = clock(0.2)
        body = glide(_ratio(pitch) * (62 + 70 * np.exp(-t / 0.025))) * decay(0.2, 0.05, 0.004)
        add(out, lowpass(np.tanh(3 * body), 900), at, gain)
    return out


def fail(pitch: float) -> Audio:
    """Bonk. Then a smaller, lower bonk."""
    out = _canvas(0.5)
    for at, freq, gain in ((0, 233, 1.0), (0.14, 175, 0.75)):
        t = clock(0.3)
        tone = glide(_ratio(pitch) * freq * (1 + 0.12 * np.exp(-t / 0.012))) * decay(0.3, 0.05, 0.001)
        add(out, np.tanh(1.8 * tone), at, 0.8 * gain)
        add(out, wood(_ratio(pitch) * freq * 2.76, 0.12), at, 0.6 * gain)
    return out


def fall_short(pitch: float) -> Audio:
    """`fail` for a bright film: two soft notes, falling, over a groove that keeps going."""
    out = _canvas(0.8)
    for at, note, gain in ((0, 63, 1.0), (0.14, 58, 0.8)):
        add(out, mallet(note + pitch, 0.45), at, 0.7 * gain)
        add(out, wood(_ratio(pitch) * 420, 0.1), at, 0.3 * gain)
    return out + 0.2 * reverb(out, 0.6)


def passed(pitch: float, *, bright: bool = False) -> Audio:
    """The chord the theme keeps promising, rolled by hand, with a chime on top."""
    out = _canvas(1.6)
    for i, note in enumerate((44, *CHORDS["Ab69"], 68)):
        add(out, keys(note + pitch, 1.4, touch=0.8, bright=bright), 0.012 * i, 0.3)
    add(out, thump(32 + pitch, 0.6), 0, 0.5)
    add(out, hat(0.2, 0.06), 0, 0.3)
    for i, note in enumerate((75, 80)):
        add(out, chime(note + pitch, 1.2), 0.06 * i, 0.35)
    return out + 0.25 * reverb(out, 1.0)


def fall(pitch: float, drop: float = 2 * BEAT) -> Audio:
    """A slide whistle that dives for `drop` seconds, then a soft landing."""
    out = _canvas(drop + 0.5)
    x = clock(drop) / drop
    wobble = 1 + 0.018 * np.sin(2 * np.pi * 8 * x * drop) * x
    freqs = _ratio(pitch) * 1500 * (330 / 1500) ** (x**1.3) * wobble
    breath = bandpass(noise(drop, 34, 1), 700, 2400)[:, 0] * 0.12
    whistle = glide(freqs) + 0.15 * glide(freqs * 2) + breath
    add(out, whistle * np.clip((1 - x) / 0.06, 0, 1) * np.minimum(x / 0.04, 1) * (1 - 0.35 * x), 0, 0.5)
    add(out, thump(34 + pitch, 0.4), drop, 0.8)
    return out + 0.2 * reverb(out, 0.6)


def first_second(_: float) -> Audio:
    """The first second of Dendrology Battle's own music, 32,768 samples of 8 bits."""
    with wave.open(str(FIRST_SECOND)) as file:
        raw = np.frombuffer(file.readframes(file.getnframes()), np.uint8)
        game = signal.resample_poly((raw - 128.0) / 128, SR // 16, file.getframerate() // 16)
    return np.repeat(game[:, None], 2, axis=1) * np.clip((1 - clock(1.0)) / 0.006, 0, 1)[:, None]


@dataclass(frozen=True)
class Effect:
    make: Callable[..., Audio]
    level: float
    """Makes gain 1.0 in cues.json sit properly over the music."""
    duck: float = 0.0
    """How far the music drops out of the way, 0 to 1."""
    hold: float = 0.0
    """For how many seconds it stays there before easing back."""
    lead_in: float = 0.0
    """How long the sound runs before the cue, for sounds that peak on it."""
    stretches: bool = False
    """Whether a cue's length is passed to `make`. Otherwise the sound is faded out there."""


EFFECTS = {
    "impact": Effect(impact, 0.5),
    "slam": Effect(slam, 0.55),
    "hit": Effect(hit, 0.5, duck=0.15, hold=0.05),
    "whoosh": Effect(whoosh, 0.5, lead_in=0.35),
    "rise": Effect(rise, 0.6, duck=0.3, hold=BEAT * 2, stretches=True),
    "shutter": Effect(shutter, 0.4),
    "click": Effect(click, 0.4, duck=0.15, hold=0.03),
    "typing": Effect(typing, 0.4, stretches=True),
    "push": Effect(push, 0.5, duck=0.15, hold=0.05),
    "pop": Effect(pop, 0.35, duck=0.15, hold=0.03),
    "pling": Effect(pling, 0.42, duck=0.15, hold=0.15),
    "tick": Effect(tick, 0.4),
    "heartbeat": Effect(heartbeat, 0.6, duck=0.8, hold=0.42),
    "fail": Effect(fail, 0.6, duck=0.85, hold=0.4),
    "passed": Effect(passed, 0.6, duck=0.45, hold=0.2),
    "first_second": Effect(first_second, 1.5),
    "fall": Effect(fall, 0.5, duck=0.4, hold=2 * BEAT, stretches=True),
}


BRIGHT_EFFECTS = EFFECTS | {
    "impact": Effect(arrive, 0.5),
    "slam": Effect(partial(slam, bright=True), 0.55),
    "fail": Effect(fall_short, 0.6, duck=0.2, hold=0.1),
    "passed": Effect(partial(passed, bright=True), 0.6, duck=0.25, hold=0.2),
}
"""The same names in a lighter hand, for a score that is `bright`."""


def sound_of(cue: Cue, effect: Effect) -> Audio:
    pitch, pan = float(cue.get("pitch", 0)), float(cue.get("pan", 0))
    length = float(cue.get("length", 0))
    if length and effect.stretches:
        sound = effect.make(pitch, length)
    else:
        sound = effect.make(pitch)
        if length:
            fade = clock(len(sound) / SR)
            sound = sound * np.clip((length - fade) / 0.03, 0, 1)[:, None]
    return sound * np.array([min(1, 1 - pan), min(1, 1 + pan)])


def place(cues: list[Cue], length: int, *, bright: bool = False) -> tuple[Audio, Audio]:
    """The effects track, and the gain curve the music should follow under it."""
    effects = BRIGHT_EFFECTS if bright else EFFECTS
    track, bed = np.zeros((length, 2)), np.ones(length)
    for cue in cues:
        name, time = str(cue["sound"]), float(cue["time"])
        if name not in effects:
            raise ValueError(f"Unknown sound {name!r} at {time} s. Pick one of {', '.join(effects)}.")
        effect = effects[name]
        add(track, sound_of(cue, effect), time - effect.lead_in, effect.level * float(cue.get("gain", 1)))
        depth = float(cue.get("duck", effect.duck))
        if depth:
            t = np.arange(length) / SR - time
            hold = float(cue.get("length", effect.hold))
            down = np.clip((t + 0.012) / 0.012, 0, 1)
            up = np.clip((t - hold) / 0.25, 0, 1)
            bed = np.minimum(bed, 1 - depth * down * (1 - up))
    return track, bed
