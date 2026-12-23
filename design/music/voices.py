"""The instruments that play notes, shared by the song and the sound effects."""

import numpy as np
from synth import SR, Audio, adsr, bandpass, clock, decay, hz, lowpass, noise, pulse, rng, saw, stereo


def keys(midi: float, seconds: float, *, touch: float = 0.7, bright: bool = False) -> Audio:
    """An electric piano: a sine bent by another sine, brighter the harder it is struck. Slow tremolo."""
    t = clock(seconds)
    freq = hz(midi)
    bark = 1.5 * touch * np.exp(-t / 0.35) + 0.25
    level, ring = (0.42, 0.07) if bright else (0.34, 0.05)
    tine = level * touch * np.exp(-t / ring) * np.sin(2 * np.pi * min(freq * 7, 3600) * t)
    tone = np.sin(2 * np.pi * freq * t + bark * np.sin(2 * np.pi * freq * t)) + tine
    env = adsr(seconds, 0.003, 1.1, 0.12, min(0.09, seconds / 3))
    sway = 0.16 * np.sin(2 * np.pi * 4.3 * t)
    return (np.tanh(1.2 * tone) * env)[:, None] * np.stack([1 + sway, 1 - sway], axis=1)


def mallet(midi: float, seconds: float) -> Audio:
    """The hook's voice: a muted pluck, round in the middle and soft at the front."""
    t = clock(seconds)
    freq = hz(midi)
    body = np.sin(2 * np.pi * freq * t) + 0.45 * np.sin(4 * np.pi * freq * t) * np.exp(-t / 0.09)
    knock = 0.3 * np.sin(2 * np.pi * min(freq * 3.93, 3800) * t) * np.exp(-t / 0.018)
    under = 0.5 * np.sin(np.pi * freq * t) * np.exp(-t / 0.25)
    return stereo((body + knock + under) * adsr(seconds, 0.002, 0.28, 0.1, min(0.05, seconds / 3)))


def chip(midi: float, seconds: float, duty: float = 0.5) -> Audio:
    """The game's signature: one console note, heard through a small warm speaker."""
    env = adsr(seconds, 0.003, 0.08, 0.2, min(0.03, seconds / 3))
    return lowpass(pulse(hz(midi), seconds, duty) * env, 2600)


def bass(midi: float, seconds: float, *, slide: float = 0) -> Audio:
    """Round and close. `slide` starts it that many semitones away. The octave above is what a phone hears."""
    t = clock(seconds)
    freqs = hz(midi) * 2 ** (slide * np.exp(-t / 0.03) / 12)
    phase = 2 * np.pi * np.cumsum(freqs) / SR
    tone = np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.22 * np.sin(3 * phase) + 0.12 * np.sin(4 * phase)
    return stereo(np.tanh(1.5 * tone) * adsr(seconds, 0.004, 0.35, 0.55, min(0.03, seconds / 3)))


def pad(pitches: tuple[int, ...], seconds: float, *, tone: float = 1100, attack: float = 0.15) -> Audio:
    """A soft bed of slightly detuned waves with the top taken off."""
    out = np.zeros((len(clock(seconds)), 2))
    for n, midi in enumerate(pitches):
        for side, cents in ((-0.6, -5), (0.6, 5)):
            freq = hz(midi) * 2 ** (cents / 1200)
            wave = saw(rng(midi + cents).random() + freq * clock(seconds), freq / SR)
            out += stereo(wave, side * (-1) ** n)
    return lowpass(out, tone) * adsr(seconds, attack, 1, 1, min(0.2, seconds / 3))[:, None] / len(pitches)


def vinyl(seconds: float) -> Audio:
    """Surface noise and the odd crackle."""
    dice = rng(41)
    out = 0.05 * bandpass(noise(seconds, 40), 300, 5000)
    count = round(seconds * 9)
    ticks = np.zeros_like(out)
    ticks[dice.integers(0, len(out), count), dice.integers(0, 2, count)] = dice.uniform(0.3, 1, count) ** 2
    return out + 2.5 * bandpass(ticks, 700, 4500)


def chime(midi: float, seconds: float = 1.0) -> Audio:
    """A warm bell with no glassy partials."""
    t = clock(seconds)
    freq = hz(midi)
    tone = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t) * np.exp(-t / 0.12)
    return stereo(tone * decay(seconds, seconds / 3.5, 0.003))
