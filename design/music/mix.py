"""Mastering, loudness measurement (ITU-R BS.1770) and WAV output."""

import wave
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from synth import SR, Audio, highpass, lowpass, samples

TARGET_LUFS = -15.0
"""Quieter than most trailers on purpose: it keeps the drums breathing."""
CEILING_DBTP = -2.0
"""Room for other true-peak meters, and for the overshoot that AAC adds."""
OVERSAMPLE = 4


def loudness(x: Audio) -> float:
    """Integrated LUFS with both gates."""
    shelf = [1.53512485958697, -2.69169618940638, 1.19839281085285, 1.0, -1.69065929318241, 0.73248077421585]
    high = [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621]
    weighted = signal.sosfilt(np.array([shelf, high]), x, axis=0)
    total = np.concatenate([[0.0], np.cumsum((weighted**2).sum(axis=1))])
    window, hop = samples(0.4), samples(0.1)
    starts = np.arange(0, len(x) - window + 1, hop)
    power = np.maximum((total[starts + window] - total[starts]) / window, 1e-12)
    power = power[-0.691 + 10 * np.log10(power) > -70]
    power = power[power > 0.1 * power.mean()]
    return float(-0.691 + 10 * np.log10(power.mean()))


def peaks(x: Audio) -> Audio:
    """The highest inter-sample peak of either channel, per sample."""
    up = np.abs(signal.resample_poly(x, OVERSAMPLE, 1, axis=0)).max(axis=1)
    return np.asarray(up.reshape(-1, OVERSAMPLE).max(axis=1))


def glue(x: Audio, threshold: float, ratio: float = 2.2) -> Audio:
    """A slow bus compressor that pulls the sections together."""
    level = np.sqrt(ndimage.uniform_filter1d((x**2).mean(axis=1), samples(0.12)) + 1e-12)
    gain = np.minimum(1, (level / threshold) ** (1 / ratio - 1))
    return x * gain[:, None]


def limit(x: Audio) -> Audio:
    """Look-ahead limiter: hold the needed gain for 3 ms each side, smooth it, never overshoot."""
    ceiling, window = 10 ** (CEILING_DBTP / 20), samples(0.003) | 1
    need = np.minimum(1, ceiling / np.maximum(peaks(x), 1e-9))
    held = ndimage.minimum_filter1d(need, 2 * window - 1)
    return x * ndimage.uniform_filter1d(held, window)[:, None]


def shape_width(x: Audio, freq: float = 130) -> Audio:
    """Mono below `freq`, wider above 400 Hz. Zero-phase, so the centre is untouched."""
    side = (x[:, :1] - x[:, 1:]) / 2
    pole = signal.butter(2, freq, "high", fs=SR, output="sos")
    side = signal.sosfiltfilt(pole, side, axis=0)
    mid = x.mean(axis=1, keepdims=True)
    side += 0.3 * signal.sosfiltfilt(signal.butter(1, 400, "high", fs=SR, output="sos"), side, axis=0)
    return np.concatenate([mid + side, mid - side], axis=1)


def master(x: Audio, *, bright: bool = False) -> Audio:
    x = shape_width(highpass(x, 30))
    if bright:
        # Less wool in the low middle, and air from above the range where it would bite.
        wool = lowpass(x, 480, 1) - lowpass(x, 180, 1)
        x = x - 0.3 * wool + 0.15 * highpass(x, 2600, 1) + 1.2 * highpass(x, 7500, 1)
        x = lowpass(x, 17_000)
    else:
        # Less wool in the low middle, a little air on top, nothing above 15 kHz.
        x = x - 0.18 * (lowpass(x, 480, 1) - lowpass(x, 220, 1)) + 0.45 * highpass(x, 2600, 1)
        x = lowpass(x, 15_000)
    x = glue(x / np.sqrt((x**2).mean()) * 0.2, 0.26, 1.7)
    x[-samples(0.12) :] *= np.linspace(1, 0, samples(0.12))[:, None] ** 2
    gain = 10 ** ((TARGET_LUFS - loudness(x)) / 20)
    for _ in range(5):
        # Soft saturation rounds the drums before the limiter has to.
        out = limit(np.tanh(x * gain * 0.6) / 0.6)
        error = TARGET_LUFS - loudness(out)
        if abs(error) < 0.05:
            break
        gain *= 10 ** (error / 20)
    return out


def write_wav(path: Path, x: Audio) -> None:
    """24-bit PCM."""
    pcm = np.round(x * (2**23 - 1)).astype("<i4").reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, :3]
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(3)
        file.setframerate(SR)
        file.writeframes(pcm.tobytes())
