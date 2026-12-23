"""Oscillators, envelopes, filters and space. Everything returns float64 arrays, stereo as (samples, 2)."""

import numpy as np
import numpy.typing as npt
from scipy import signal

SR = 48_000
Audio = npt.NDArray[np.float64]


def samples(seconds: float) -> int:
    return round(seconds * SR)


def clock(seconds: float) -> Audio:
    return np.arange(samples(seconds)) / SR


def hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


def rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def _blep(phase: Audio, step: Audio | float) -> Audio:
    """PolyBLEP correction, which rounds off the corner that would otherwise alias."""
    step = np.broadcast_to(np.asarray(step, dtype=np.float64), phase.shape)
    out = np.zeros_like(phase)
    low, high = phase < step, phase > 1 - step
    a = phase[low] / step[low]
    out[low] = 2 * a - a * a - 1
    b = (phase[high] - 1) / step[high]
    out[high] = b * b + 2 * b + 1
    return out


def saw(phase: Audio, step: Audio | float) -> Audio:
    phase = phase % 1
    return 2 * phase - 1 - _blep(phase, step)


def pulse(freq: float, seconds: float, duty: float = 0.25) -> Audio:
    """The square-ish voice of an 8-bit console."""
    phase, step = clock(seconds) * freq, freq / SR
    return 0.5 * (saw(phase, step) - saw(phase + 1 - duty, step))


def supersaw(freq: float, seconds: float, *, cents: float = 16, voices: int = 7, seed: int = 0) -> Audio:
    """Detuned saws fanned across the stereo field."""
    spread = np.linspace(-1, 1, voices)
    freqs = freq * 2 ** (spread * cents / 1200)
    start = rng(seed).random(voices)
    waves = saw(start[:, None] + freqs[:, None] * clock(seconds), (freqs / SR)[:, None])
    # Alternate sides so that neighbours in pitch are far apart in space.
    pan = np.abs(spread) * np.where(np.arange(voices) % 2, 1, -1) * 0.85
    angle = (pan + 1) * np.pi / 4
    gains = np.stack([np.cos(angle), np.sin(angle)], axis=1)
    return waves.T @ gains / np.sqrt(voices)


def noise(seconds: float, seed: int, channels: int = 2) -> Audio:
    return rng(seed).uniform(-1, 1, (samples(seconds), channels))


def glide(freqs: Audio) -> Audio:
    """A sine that follows a frequency curve, starting at phase zero."""
    return np.sin(2 * np.pi * (np.cumsum(freqs) - freqs[0]) / SR)


def adsr(seconds: float, attack: float, decay: float, sustain: float, release: float) -> Audio:
    """Release happens inside `seconds`, so a note always ends at zero."""
    t = clock(seconds)
    body = sustain + (1 - sustain) * np.exp(-np.maximum(t - attack, 0) / max(decay, 1e-4))
    return np.minimum(t / attack, 1) * body * np.clip((seconds - t) / release, 0, 1)


def decay(seconds: float, tau: float, attack: float = 0.0008) -> Audio:
    return adsr(seconds, attack, tau, 0, min(0.02, seconds / 4))


def stereo(mono: Audio, pan: float = 0) -> Audio:
    angle = (pan + 1) * np.pi / 4
    return np.sqrt(2) * mono[:, None] * np.array([np.cos(angle), np.sin(angle)])


def lowpass(x: Audio, freq: float, order: int = 2) -> Audio:
    return np.asarray(signal.sosfilt(signal.butter(order, freq, "low", fs=SR, output="sos"), x, axis=0))


def highpass(x: Audio, freq: float, order: int = 2) -> Audio:
    return np.asarray(signal.sosfilt(signal.butter(order, freq, "high", fs=SR, output="sos"), x, axis=0))


def bandpass(x: Audio, low: float, high: float) -> Audio:
    return highpass(lowpass(x, high), low)


def sweep(x: Audio, cutoff: Audio, *, resonance: float = 0.0, steps: int = 10) -> Audio:
    """A moving low-pass: a bank of fixed filters, crossfaded along the cutoff curve."""
    grid = np.geomspace(max(cutoff.min(), 40), min(cutoff.max() * 1.001, 20_000), steps)
    place = np.interp(np.log(cutoff), np.log(grid), np.arange(steps))
    out = np.zeros_like(x)
    for i, freq in enumerate(grid):
        weight = np.clip(1 - np.abs(place - i), 0, 1)[:, None]
        if weight.any():
            band = lowpass(x, freq)
            if resonance:
                band = band + resonance * bandpass(x, freq / 1.2, min(freq * 1.2, 21_000))
            out += weight * band
    return out


def reverb(x: Audio, seconds: float, *, tone: float = 6500, seed: int = 99) -> Audio:
    """Convolve with decaying noise. The low cut keeps the bass dry and mono."""
    tail = noise(seconds, seed) * np.exp(-6.2 * clock(seconds) / seconds)[:, None]
    tail[: samples(0.012)] = 0
    tail = highpass(lowpass(tail, tone), 260)
    tail /= np.sqrt((tail**2).sum(axis=0))
    return np.asarray(signal.fftconvolve(x, tail, axes=0))[: len(x)]


def ping_pong(x: Audio, seconds: float, *, feedback: float = 0.42, taps: int = 6) -> Audio:
    """Echoes that swap sides on every repeat."""
    out = np.zeros_like(x)
    mono = highpass(x.mean(axis=1, keepdims=True), 350)
    for i in range(1, taps + 1):
        shift = samples(seconds * i)
        if shift >= len(x):
            break
        side = np.array([1.0, 0.25]) if i % 2 else np.array([0.25, 1.0])
        out[shift:] += feedback**i * mono[: len(x) - shift] * side
    return out


def add(track: Audio, sound: Audio, time: float, gain: float = 1.0) -> None:
    """Mix `sound` into `track` in place at `time`, trimming whatever falls outside."""
    at = samples(time)
    if at < 0:
        sound, at = sound[-at:], 0
    end = min(len(track), at + len(sound))
    if end > at:
        track[at:end] += gain * (sound[: end - at] if sound.ndim == 2 else sound[: end - at, None])
