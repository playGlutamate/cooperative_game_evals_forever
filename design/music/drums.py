"""Drum voices, shared by the song and the sound effects."""

import numpy as np
from synth import (
    Audio,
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
    samples,
    stereo,
    sweep,
)


def kick(seconds: float = 0.36) -> Audio:
    t = clock(seconds)
    body = glide(50 + 150 * np.exp(-t / 0.022) + 700 * np.exp(-t / 0.0035)) * adsr(
        seconds, 0.0005, 0.11, 0, 0.08
    )
    click = highpass(noise(seconds, 1, 1), 2500)[:, 0] * np.exp(-t / 0.004)
    return stereo(np.tanh(2.2 * body) * 0.9 + 0.35 * click)


def boom(seconds: float = 1.6, midi: float = 29) -> Audio:
    """A cinematic low hit that settles on `midi`. Match the bass note, or the two beat against each other."""
    t = clock(seconds)
    # 80 Hz over 50 ms adds four whole cycles, so the boom ends in phase with a sub on the same note.
    body = glide(hz(midi) + 80 * np.exp(-t / 0.05)) * adsr(seconds, 0.001, seconds / 5, 0, 0.2)
    crack = lowpass(noise(seconds, 2), 3200) * np.exp(-t / 0.05)[:, None]
    return stereo(np.tanh(2.0 * body)) + 0.7 * crack


def snare(seconds: float = 0.32, *, seed: int = 3) -> Audio:
    t = clock(seconds)
    shell = glide(185 + 130 * np.exp(-t / 0.012)) * decay(seconds, 0.07)
    rattle = bandpass(noise(seconds, seed), 900, 11_000) * decay(seconds, 0.085)[:, None]
    return np.tanh(1.5 * (stereo(shell) * 0.8 + rattle * 1.1))


def clap(seconds: float = 0.3) -> Audio:
    """The body starts on the beat and the flams follow it, so the onset stays on the grid."""
    t = clock(seconds)
    env = np.exp(-t / 0.075) * np.minimum(t / 0.0005, 1)
    for late in (0.011, 0.022):
        env += 0.8 * np.where(t > late, np.exp(-(t - late) / 0.008), 0)
    return bandpass(noise(seconds, 4), 850, 9000) * env[:, None] * 0.9


def hat(seconds: float = 0.05, tau: float = 0.016) -> Audio:
    return highpass(noise(seconds, 5), 7500, 4) * decay(seconds, tau)[:, None]


def crash(seconds: float = 2.2) -> Audio:
    return highpass(noise(seconds, 6), 3800) * decay(seconds, seconds / 4.5)[:, None]


def tom(midi: float, seconds: float = 0.5) -> Audio:
    t = clock(seconds)
    freq = hz(midi)
    skin = glide(freq * (1 + 0.9 * np.exp(-t / 0.03))) * decay(seconds, 0.14)
    slap = bandpass(noise(seconds, 7), 200, 2600) * np.exp(-t / 0.018)[:, None]
    return stereo(np.tanh(1.8 * skin)) + 0.5 * slap


def block(freq: float = 1900, seconds: float = 0.05) -> Audio:
    """A clock tick."""
    t = clock(seconds)
    tone = np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2.71 * t)
    return stereo(tone * decay(seconds, 0.009, 0.0003))


def riser(seconds: float, low: float = 300, high: float = 14_000, *, midi: float = 53) -> Audio:
    """Noise and a tone that climb together and stop dead at the end."""
    x = clock(seconds) / seconds
    air = sweep(noise(seconds, 8), low * (high / low) ** x, resonance=1.2) * (x**1.8)[:, None]
    freqs = hz(midi) * 2 ** (2 * x**1.5)
    tone = np.tanh(3 * glide(freqs)) + 0.6 * glide(freqs * 1.007)
    air[-samples(0.004) :] *= np.linspace(1, 0, samples(0.004))[:, None]
    fade = np.clip((1 - x) * seconds / 0.004, 0, 1)
    return air + stereo(highpass(tone, 300) * x**2.5 * fade) * 0.16


def blip(midi: float, seconds: float, duty: float = 0.25) -> Audio:
    """One plucked chiptune note."""
    return pulse(hz(midi), seconds, duty) * adsr(seconds, 0.001, 0.09, 0.25, min(0.03, seconds / 3))
