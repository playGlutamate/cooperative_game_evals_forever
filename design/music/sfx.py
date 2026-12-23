"""Sound effects, each a function of an optional pitch shift in semitones. cues.json says when they play."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from drums import block, boom, clap, crash, kick, riser
from song import BEAT, stab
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
    pulse,
    reverb,
    rng,
    samples,
    stereo,
    sweep,
)

Cue = dict[str, float | str]


def _canvas(seconds: float) -> Audio:
    return np.zeros((samples(seconds), 2))


def impact(pitch: float) -> Audio:
    out = _canvas(2.0)
    add(out, boom(midi=29 + pitch), 0, 0.9)
    add(out, crash(1.8), 0, 0.5)
    add(out, lowpass(noise(0.3, 30), 1800) * decay(0.3, 0.06)[:, None], 0, 0.9)
    return out + 0.25 * reverb(out, 1.6)


def whoosh(pitch: float) -> Audio:
    """Swells for 0.35 s before the cue, peaks on it, then falls away."""
    seconds = 0.8
    t = clock(seconds)
    rise = np.where(t < 0.35, (t / 0.35) ** 2.5, np.exp(-(t - 0.35) / 0.11))
    curve = 2 ** (pitch / 12) * (350 + 7500 * rise)
    air = sweep(noise(seconds, 31, 1), curve, resonance=1.5)[:, 0]
    pan = np.clip((t - 0.35) * 3, -0.9, 0.9)
    angle = (pan + 1) * np.pi / 4
    sides = np.stack([np.cos(angle), np.sin(angle)], axis=1)
    return highpass(air[:, None] * sides * 1.4, 250) * (rise * np.clip((seconds - t) / 0.05, 0, 1))[:, None]


def click(pitch: float) -> Audio:
    """A mouse button: down, then up."""
    out = _canvas(0.12)
    snap = bandpass(noise(0.03, 32, 1), 1500, 9000)[:, 0] * decay(0.03, 0.004, 0.0002)
    add(out, snap + 0.5 * np.sin(2 * np.pi * hz(96 + pitch) * clock(0.03)) * decay(0.03, 0.006), 0, 1.2)
    add(out, snap, 0.055, 0.45)
    return out


def rise(pitch: float, seconds: float = BEAT * 2) -> Audio:
    """Noise and a tone that climb for `seconds` and stop dead. Put a hit where it ends."""
    x = clock(seconds) / seconds
    growl = np.tanh(5 * glide(hz(29 + pitch) * 4**x) * x**1.5) * np.clip((1 - x) * seconds / 0.004, 0, 1)
    return 1.4 * riser(seconds, 500, 15_000, midi=53 + pitch) + stereo(0.5 * growl)


def suck(pitch: float) -> Audio:
    """A crash played backwards. It is cut off on the cue, where the music drops out with it."""
    seconds = 0.4
    x = clock(seconds) / seconds
    env = np.clip((1 - x) / 0.01, 0, 1)
    air = highpass(noise(seconds, 37), 1200) * (x**3 * env)[:, None]
    return air + stereo(0.5 * glide(hz(41 + pitch) * 3**x) * x**2 * env)


def shutter(pitch: float) -> Audio:
    """A camera: two snaps of the curtain."""
    out = _canvas(0.16)
    snap = bandpass(noise(0.06, 36), 1800, 12_000) * decay(0.06, 0.012, 0.0003)[:, None]
    add(out, snap, 0, 1.0)
    add(out, snap, 0.05, 0.6)
    return out


def typing(pitch: float, seconds: float = 1.3) -> Audio:
    """Fast, uneven keystrokes until `seconds` is up."""
    out, dice, at = _canvas(seconds + 0.12), rng(35), 0.0
    while at < seconds:
        key = bandpass(noise(0.04, int(dice.integers(1000)), 1), 900, 6500)[:, 0] * decay(0.04, 0.006, 0.0003)
        thock = glide(np.full(samples(0.04), hz(62 + pitch + dice.uniform(-3, 3)))) * decay(0.04, 0.01)
        add(out, stereo(key + 0.4 * thock, dice.uniform(-0.3, 0.3)), at, dice.uniform(0.6, 1))
        at += dice.uniform(0.045, 0.1)
    return out


def hit(pitch: float) -> Audio:
    """A tight punch for a title or caption."""
    out = _canvas(0.4)
    add(out, kick(), 0, 0.9)
    add(out, clap(), 0, 0.6)
    return out + 0.2 * reverb(out, 0.4)


def heartbeat(pitch: float) -> Audio:
    """Lub-dub, loud enough in the low mids for a phone speaker."""
    out = _canvas(0.4)
    for at, gain in ((0, 1.0), (0.13, 0.7)):
        t = clock(0.2)
        beat = np.tanh(
            4 * glide(2 ** (pitch / 12) * (58 + 70 * np.exp(-t / 0.025))) * decay(0.2, 0.05, 0.003)
        )
        add(out, beat, at, gain)
    return out


def pop(pitch: float) -> Audio:
    """A bubble bursting."""
    t = clock(0.09)
    return stereo(glide(2 ** (pitch / 12) * (380 + 900 * t / 0.09)) * decay(0.09, 0.03))


def tick(pitch: float) -> Audio:
    """The move counter losing one."""
    out = _canvas(0.2)
    add(out, block(1700 * 2 ** (pitch / 12)), 0, 1.0)
    low = glide(180 + 160 * np.exp(-clock(0.1) / 0.008)) * decay(0.1, 0.02)
    add(out, low, 0, 0.7)
    return out + 0.15 * reverb(out, 0.25)


def push(pitch: float) -> Audio:
    """A woolly shove: a low thud with a soft scrape."""
    out = _canvas(0.3)
    thud = glide(2 ** (pitch / 12) * (95 + 130 * np.exp(-clock(0.18) / 0.02))) * decay(0.18, 0.05)
    add(out, np.tanh(1.8 * thud), 0, 0.9)
    add(out, bandpass(noise(0.22, 33), 500, 2800) * adsr(0.22, 0.01, 0.05, 0, 0.05)[:, None], 0, 0.6)
    return out


def pling(pitch: float) -> Audio:
    """A sheep safely in the pen. Up a fourth, like picking up a coin."""
    out = _canvas(0.9)
    for i, (note, seconds) in enumerate(((84, 0.07), (89, 0.6))):
        t = clock(seconds)
        freq = hz(note + pitch)
        tone = pulse(freq, seconds, 0.5) * 0.6 + np.sin(4 * np.pi * freq * t) * 0.4
        add(out, tone * decay(seconds, 0.05 + 0.13 * i), 0.07 * i, 0.8)
    return out + 0.2 * reverb(out, 0.7)


def fail(pitch: float) -> Audio:
    """Sour on purpose: a tritone cluster that sags."""
    seconds = 0.8
    t = clock(seconds)
    sag = 2 ** ((pitch - 1.5 * np.clip((t - 0.12) / 0.5, 0, 1)) / 12)
    out = _canvas(seconds)
    for note in (41, 47, 53, 54, 59):
        add(out, stereo(np.tanh(4 * glide(hz(note) * sag)), (note % 3 - 1) * 0.5), 0, 0.22)
    out = lowpass(out, 2600) * adsr(seconds, 0.002, 0.3, 0.3, 0.2)[:, None]
    add(out, kick(), 0, 0.6)
    return out


def win(pitch: float) -> Audio:
    """Ab major, the chord the theme keeps promising, with a run up to it that starts on the cue."""
    out = _canvas(1.5)
    chord = stab("Ab", 1.3 / (BEAT / 4), cutoff=10_000)
    add(out, chord * np.exp(-clock(1.3) / 0.45)[: len(chord), None], 0, 1.0)
    add(out, kick(), 0, 0.9)
    add(out, clap(), 0, 0.5)
    add(out, crash(1.3), 0, 0.45)
    for i, note in enumerate((80, 84, 87, 92)):
        seconds = 0.8 if i == 3 else 0.09
        env = decay(seconds, 0.26 if i == 3 else 0.06)
        add(out, pulse(hz(note + pitch), seconds, 0.25) * env, BEAT / 8 * i, 0.5)
    return out + 0.25 * reverb(out, 1.2)


def fall(pitch: float, drop: float = 2 * BEAT) -> Audio:
    """A whistle that dives for `drop` seconds, then a puff of dust as it lands."""
    out = _canvas(drop + 0.5)
    x = clock(drop) / drop
    wobble = 1 + 0.012 * np.sin(2 * np.pi * 9 * x * drop)
    freqs = 2 ** (pitch / 12) * 2300 * (260 / 2300) ** (x**1.35) * wobble
    whistle = glide(freqs) + 0.18 * glide(freqs * 2)
    add(out, whistle * np.clip((1 - x) / 0.06, 0, 1) * np.minimum(x / 0.01, 1) * (1 - 0.45 * x), 0, 0.6)
    add(out, lowpass(noise(0.4, 34), 1100) * decay(0.4, 0.08)[:, None], drop, 1.0)
    add(out, kick(), drop, 0.8)
    return out + 0.25 * reverb(out, 0.9)


def slam(pitch: float) -> Audio:
    """The logo landing: a low hit under struck metal."""
    out = 0.9 * impact(pitch)
    t = clock(1.4)
    for i, ratio in enumerate((1, 1.51, 2.27, 2.98, 4.13, 5.44)):
        ring = np.sin(2 * np.pi * hz(56 + pitch) * ratio * t) * np.exp(-t * (3 + 1.6 * i))
        add(out, stereo(ring * np.clip((1.4 - t) / 0.05, 0, 1), 0.6 * (-1) ** i), 0, 0.16)
    return out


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
    "impact": Effect(impact, 0.55),
    "whoosh": Effect(whoosh, 0.5, lead_in=0.35),
    "click": Effect(click, 0.75),
    "rise": Effect(rise, 1.1, duck=0.3, hold=BEAT * 2, stretches=True),
    "suck": Effect(suck, 0.7, duck=0.85, hold=0.1, lead_in=0.4),
    "shutter": Effect(shutter, 0.55),
    "typing": Effect(typing, 0.5, stretches=True),
    "hit": Effect(hit, 0.6),
    "heartbeat": Effect(heartbeat, 0.9, duck=0.88, hold=0.42),
    "pop": Effect(pop, 0.6),
    "tick": Effect(tick, 0.52),
    "push": Effect(push, 0.85),
    "pling": Effect(pling, 0.36),
    "fail": Effect(fail, 0.75, duck=0.9, hold=0.45),
    "win": Effect(win, 0.8, duck=0.75, hold=0.25),
    "fall": Effect(fall, 0.5, duck=0.45, hold=2 * BEAT, stretches=True),
    "slam": Effect(slam, 0.5),
}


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


def place(cues: list[Cue], length: int) -> tuple[Audio, Audio]:
    """The effects track, and the gain curve the music should follow under it."""
    track, bed = np.zeros((length, 2)), np.ones(length)
    for cue in cues:
        name, time = str(cue["sound"]), float(cue["time"])
        if name not in EFFECTS:
            raise ValueError(f"Unknown sound {name!r} at {time} s. Pick one of {', '.join(EFFECTS)}.")
        effect = EFFECTS[name]
        add(track, sound_of(cue, effect), time - effect.lead_in, effect.level * float(cue.get("gain", 1)))
        depth = float(cue.get("duck", effect.duck))
        if depth:
            t = np.arange(length) / SR - time
            hold = float(cue.get("length", effect.hold))
            down = np.clip((t + 0.012) / 0.012, 0, 1)
            up = np.clip((t - hold) / 0.25, 0, 1)
            bed = np.minimum(bed, 1 - depth * down * (1 - up))
    return track, bed
