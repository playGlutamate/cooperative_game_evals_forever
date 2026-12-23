"""Drum voices: soft, dusty and short, shared by the song and the sound effects."""

import numpy as np
from synth import Audio, adsr, bandpass, clock, decay, glide, hz, lowpass, noise, stereo


def kick(seconds: float = 0.34) -> Audio:
    t = clock(seconds)
    body = glide(49 + 105 * np.exp(-t / 0.024)) * adsr(seconds, 0.001, 0.1, 0, 0.08)
    beater = bandpass(noise(seconds, 1, 1), 500, 3000)[:, 0] * np.exp(-t / 0.006)
    return stereo(np.tanh(1.7 * body) * 0.9 + 0.5 * beater)


def snare(seconds: float = 0.24, *, seed: int = 3, bright: bool = False) -> Audio:
    """A dusty backbeat: a short drum head, loose wires with the top rolled off, and a rim knock.

    In a bright mix the wires stop lower, because the mix lifts the top again.
    """
    t = clock(seconds)
    head = glide(178 + 60 * np.exp(-t / 0.012)) * decay(seconds, 0.05)
    wires = bandpass(noise(seconds, seed), 700, 3000 if bright else 3800) * decay(seconds, 0.055)[:, None]
    rim = np.sin(2 * np.pi * 840 * t) * np.exp(-t / 0.007)
    return np.tanh(1.2 * (stereo(0.8 * head + 0.35 * rim) + 1.1 * wires))


def hat(seconds: float = 0.05, tau: float = 0.014) -> Audio:
    return bandpass(noise(seconds, 5), 5500, 10_500) * decay(seconds, tau, 0.0015)[:, None]


def shaker(seconds: float = 0.09) -> Audio:
    return bandpass(noise(seconds, 6), 3800, 8500) * adsr(seconds, 0.018, 0.025, 0, 0.02)[:, None]


def wood(freq: float = 900, seconds: float = 0.09) -> Audio:
    """A wooden block, struck with something soft."""
    t = clock(seconds)
    tone = np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2.57 * t) * np.exp(-t / 0.008)
    return stereo(tone * decay(seconds, 0.016, 0.001))


def thump(midi: float = 29, seconds: float = 0.9) -> Audio:
    """A felt mallet on a big drum. Tune it to the bass note, or the two beat against each other."""
    t = clock(seconds)
    # 80 Hz over 50 ms adds four whole cycles, so the tail ends in phase with a bass on the same note.
    body = glide(hz(midi) + 80 * np.exp(-t / 0.05)) * adsr(seconds, 0.002, seconds / 4.5, 0, 0.2)
    felt = lowpass(noise(seconds, 2), 1500) * np.exp(-t / 0.03)[:, None]
    return stereo(np.tanh(1.4 * body)) + 0.8 * felt
