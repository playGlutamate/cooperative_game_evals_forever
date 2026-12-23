"""The theme: A flat major with a minor streak, 128 BPM, 16 bars. One function per scene of the trailer.

Morning two-step: bright electric piano, a round bass that keeps moving, light swung drums, and a muted mallet
for the hook, which leans, returns and drops a sixth (Ab G Ab, down to C).

The tests end on TAG, the hook turned upside down so that it climbs home: the sound of a result.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
from drums import hat, kick, shaker, snare, thump, wood
from scipy import ndimage
from synth import SR, Audio, add, clock, highpass, lowpass, ping_pong, reverb, samples, stereo, sweep, tape
from voices import bass, chime, chip, keys, mallet, pad, vinyl

BEAT = 60 / 128
STEP = BEAT / 4
BAR = 4 * BEAT
BARS = 16
LENGTH = samples(BARS * BAR)
SWING = 0.17
"""How late every second sixteenth falls, as a fraction of a sixteenth. Beats and eighths stay on the grid."""

Note = tuple[float, int, float]
"""(step in sixteenths, midi pitch, length in sixteenths)"""

THEME: list[Note] = [
    *[(0, 80, 2), (2, 79, 1), (3, 80, 3), (6, 72, 2), (8, 77, 3), (11, 75, 1), (12, 77, 4)],
    *[(16, 75, 2), (18, 73, 1), (19, 75, 3), (22, 68, 2), (24, 70, 2), (26, 72, 2), (28, 79, 4)],
]
TAG: list[Note] = [(0, 75, 2), (2, 73, 1), (3, 75, 3), (6, 80, 2)]
BASSLINE: list[Note] = [
    *[(0, 32, 3), (3, 44, 1), (6, 39, 2), (8, 37, 3), (11, 41, 1), (13, 44, 1), (14, 31, 2)],
    *[(16, 29, 3), (19, 41, 1), (22, 32, 1), (23, 37, 1), (24, 39, 3), (27, 43, 1), (29, 39, 1), (30, 31, 2)],
]
"""Under THEME and LOOP. It walks into every change, and the last G leans back into Ab."""
CHORDS = {
    "Fm11": (51, 56, 58, 60),
    "Dbmaj9": (53, 56, 60, 63),
    "Ab69": (53, 58, 60, 63),
    "Eb9": (55, 58, 61, 65),
    "Bbm9": (49, 53, 56, 60),
    "C7alt": (52, 58, 63, 68),
}
ROOTS = {"Fm11": 29, "Dbmaj9": 37, "Ab69": 32, "Eb9": 39, "Bbm9": 34, "C7alt": 36}
LOOP = ("Ab69", "Dbmaj9", "Fm11", "Eb9")
"""Half a bar each, under THEME."""


def swung(step: float) -> float:
    pair, inside = divmod(step, 2)
    late = 1 + SWING
    return 2 * pair + (inside * late if inside <= 1 else late + (inside - 1) * (2 - late))


@dataclass
class Tracks:
    """One stereo buffer per instrument, plus the kick times that drive the sidechain."""

    length: int = LENGTH
    buses: dict[str, Audio] = field(default_factory=dict)
    kicks: list[float] = field(default_factory=list)
    bright: bool = False

    def put(self, name: str, sound: Audio, bar: float, step: float = 0, gain: float = 1.0) -> None:
        bus = self.buses.setdefault(name, np.zeros((self.length, 2)))
        add(bus, sound, bar * BAR + swung(step) * STEP, gain)

    def kick(self, bar: float, steps: list[float], gain: float = 1.0) -> None:
        for step in steps:
            self.put("kick", kick(), bar, step, gain)
            self.kicks.append(bar * BAR + swung(step) * STEP)


def comp(
    tr: Tracks, bar: float, chord: str | tuple[int, ...], hits: list[tuple[float, float]], gain: float = 1.0
) -> None:
    """Electric piano. `chord` is a name from CHORDS or the notes themselves. Each hit is (step, length); the
    notes are rolled by a few milliseconds, like a hand."""
    notes = CHORDS[chord] if isinstance(chord, str) else chord
    for n, (step, length) in enumerate(hits):
        for i, pitch in enumerate(notes):
            sound = keys(pitch, length * STEP - 0.004 * i, touch=0.75 if n == 0 else 0.5, bright=tr.bright)
            silent = np.zeros((samples(0.004 * i), 2))
            tr.put("keys", np.concatenate([silent, sound]), bar, step, gain * (0.5 if n == 0 else 0.38))
    if tr.bright:
        # A breath of light above the first chord.
        tr.put("bell", chime(notes[-1] + 12, 0.9), bar, hits[0][0], 0.16 * gain)


def tune(tr: Tracks, bar: float, notes: list[Note], *, gain: float = 1.0, sparkle: float = 0.0) -> None:
    for step, pitch, length in notes:
        tr.put("mallet", mallet(pitch, (length + 1.5) * STEP), bar, step, 0.6 * gain)
        if sparkle:
            tr.put("chip", chip(pitch + 12, length * STEP), bar, step, 0.3 * sparkle)


def walk(tr: Tracks, bar: float, notes: list[Note], gain: float = 1.0) -> None:
    before = notes[0][1]
    for step, pitch, length in notes:
        slide = np.clip(before - pitch, -5, 5) if length == 1 else 0
        tr.put("bass", bass(pitch, length * STEP * 0.95, slide=float(slide)), bar, step, 0.7 * gain)
        before = pitch


def groove(tr: Tracks, bar: float, *, steps: int = 16, power: float = 1.0, busy: bool = False) -> None:
    """Two-step: the kick skips the third beat, the snare never does, and ghosts fill the gaps."""
    pattern: list[float] = [0, 7, 10] if busy else [0, 10]
    tr.kick(bar, [step for step in pattern if step < steps], power)
    for step in range(steps):
        if step % 8 == 4:
            tr.put("snare", snare(bright=tr.bright), bar, step, 0.8 * power)
        if busy and step in (7, 9, 15):
            tr.put("snare", snare(0.1, seed=9, bright=tr.bright), bar, step, 0.16 * power)
        tr.put("hats", hat(), bar, step, (0.3, 0.2, 0.5, 0.26)[step % 4] * power)
        if step % 4 == 2:
            tr.put("hats", hat(0.14, 0.045), bar, step, 0.34 * power)
        if busy:
            tr.put("hats", shaker(), bar, step, (0.2, 0.34)[step % 2] * power)


def fill(tr: Tracks, bar: float, steps: list[float], gain: float = 0.5) -> None:
    """A few loose snare hits instead of a roll."""
    for i, step in enumerate(steps):
        tr.put(
            "snare",
            snare(0.14, seed=20 + i, bright=tr.bright),
            bar,
            step,
            gain * (0.6 + 0.4 * (i + 1) / len(steps)),
        )


def tag(tr: Tracks, bar: float) -> None:
    """A result: half a bar, one warm chord, and the tune climbs home."""
    groove(tr, bar, steps=8, power=0.95, busy=True)
    comp(tr, bar, "Ab69", [(0, 5), (6, 2)], 1.1)
    walk(tr, bar, [(0, 32, 3), (3, 44, 1), (6, 39, 2)])
    tune(tr, bar, TAG, sparkle=1)


def hook(tr: Tracks, bar: float) -> None:
    for i in range(2):
        groove(tr, bar + i, steps=(16, 14)[i], power=0.9, busy=i == 1)
    for i, chord in enumerate(("Ab69", "Ab69", "Dbmaj9", "Eb9")):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)][: 2 if i == 3 else 3])
    walk(tr, bar, [(0, 32, 5), (6, 32, 2), (8, 32, 3), (11, 44, 1), (14, 34, 2)], 0.85)
    walk(tr, bar + 1, [(0, 37, 5), (6, 41, 2), (8, 39, 4), (12, 43, 2)], 0.85)
    tune(tr, bar, [*THEME[:4], *[(s + 8, p, n) for s, p, n in THEME[:3]]])
    tune(tr, bar + 1, [(s - 8, p, n) for s, p, n in THEME[4:7]])
    for i, pitch in enumerate((67, 70, 75, 79)):
        tr.put("chip", chip(pitch, STEP * 1.5), bar + 1, 8 + i * 2, 0.3)
    # The drums step back for the card, an eighth before the bar. The hats carry on into the first test.
    for step, length, chord in ((-2, 5, "Fm11"), (4, 4, "Eb9")):
        comp(tr, bar + 2, chord, [(step, length)], 0.9)
        tr.put("bass", bass(ROOTS[chord], length * STEP), bar + 2, step, 0.45)
    for step in range(-2, 8):
        tr.put("hats", hat(), bar + 2, step, (0.3, 0.2, 0.5, 0.26)[step % 4])
    tr.put("mallet", mallet(75, 3 * STEP), bar + 2, 4, 0.4)
    tr.put("mallet", mallet(79, 3 * STEP), bar + 2, 6, 0.45)


def play(tr: Tracks, bar: float) -> None:
    """Three bars that never stop: losing is one more thing that happens on the way."""
    tr.put("low", thump(ROOTS["Ab69"]), bar, 0, 0.5)
    for i in range(2):
        groove(tr, bar + i, busy=True)
        for half in range(2):
            comp(tr, bar + i + half / 2, LOOP[2 * i + half], [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar, BASSLINE)
    tune(tr, bar, THEME, sparkle=1)
    fill(tr, bar + 1, [15], 0.35)

    turn = bar + 2
    groove(tr, turn, steps=8, busy=True)
    comp(tr, turn, "Bbm9", [(0, 3)])
    comp(tr, turn, "Eb9", [(4, 2), (6, 2)])
    walk(tr, turn, [(0, 34, 2), (2, 37, 1), (4, 39, 2), (6, 43, 1), (7, 31, 1)])
    tune(tr, turn, [(0, 77, 2), (2, 73, 2), (4, 75, 1), (5, 77, 1), (6, 79, 2)], sparkle=1)
    fill(tr, turn, [6, 7], 0.45)
    tag(tr, bar + 2.5)


def multiview(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS["Dbmaj9"]), bar, 0, 0.6)
    for i, chord in enumerate(("Dbmaj9", "Eb9")):
        notes = CHORDS[chord]
        tr.put("pad", pad((*notes, *(n + 12 for n in notes[1:])), BAR, tone=900 + 700 * i), bar + i, 0, 1.0)
        comp(tr, bar + i, chord, [(0, 7), (10, 5)], 0.9)
        for step in range(16):
            pitch = notes[(0, 2, 1, 3, 2, 1, 3, 2)[step % 8]] + 12
            tr.put("arp", mallet(pitch, STEP * 1.6), bar + i, step, 0.2 + 0.06 * (step % 4 == 0))
            tr.put("hats", hat(), bar + i, step, (0.14, 0.1, 0.3, 0.14)[step % 4])
        # Half time, so the lift feels weightless while the hats keep running.
        tr.put("snare", snare(bright=tr.bright), bar + i, 8, 0.65)
    walk(tr, bar, [(0, 37, 6), (7, 44, 1), (10, 41, 3), (14, 37, 2)], 0.85)
    walk(tr, bar + 1, [(0, 39, 6), (7, 46, 1), (10, 43, 3), (14, 31, 2)], 0.9)
    # The hook at half speed.
    for i, notes in enumerate((((0, 80), (4, 79), (6, 80), (12, 72)), ((0, 79), (4, 77), (6, 79), (12, 70)))):
        for step, pitch in notes:
            tr.put("bell", chime(pitch, 1.4), bar + i, step, 0.42)
    tr.kick(bar, [0, 10], 0.85)
    tr.kick(bar + 1, [0, 7, 10], 0.9)
    fill(tr, bar + 1, [12, 14, 15], 0.4)
    tag(tr, bar + 2)


def multiplayer(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(), bar, 0, 0.7)
    # Four players, four places in the stereo field, one shared figure. C against Db is the itch in it.
    figure = (68, 72, 73, 72, 65, 72, 68, 73)
    for i, (chord, steps) in enumerate((("Fm11", 16), ("Bbm9", 16), ("Eb9", 8))):
        now = bar + i
        thin = i == 2
        for step in range(steps):
            if i or step // 4 >= step % 4:
                sound = mallet(figure[step % 8], STEP * 1.5).mean(axis=1)
                pan = (-0.65, 0.65, -0.3, 0.3)[step % 4]
                tr.put("arp", stereo(sound, pan), now, step, 0.16 if thin else 0.3 + 0.05 * i)
        if thin:
            tr.put("pad", pad(CHORDS[chord], steps * STEP, tone=700), now, 0, 0.8)
            continue
        groove(tr, now, busy=i == 1, power=0.95)
        comp(tr, now, chord, [(0, 2), (3, 2), (10, 3)], 0.85)
        for step in (2, 6, 11, 14):
            tr.put("wood", wood(700 if step % 4 == 2 else 930), now, step, 0.3)
    walk(tr, bar, [(0, 29, 2), (3, 29, 1), (6, 32, 2), (8, 29, 2), (11, 41, 1), (13, 39, 1), (14, 36, 2)])
    walk(tr, bar + 1, [(0, 34, 2), (3, 34, 1), (6, 37, 2), (8, 34, 2), (11, 46, 1), (13, 41, 1), (14, 37, 2)])
    fill(tr, bar + 1, [13, 14, 15], 0.4)


def holes(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS["Dbmaj9"]), bar, 0, 0.6)
    tr.put("pad", pad(CHORDS["Dbmaj9"], BAR, tone=1000), bar, 0, 0.8)
    comp(tr, bar, "Dbmaj9", [(0, 7), (10, 5)])
    walk(tr, bar, [(0, 37, 6), (10, 44, 1), (11, 41, 2), (14, 36, 2)], 0.85)
    tune(tr, bar, [(s * 2, p, n * 2) for s, p, n in THEME[:4]], gain=0.8)
    for step in range(16):
        tr.put("hats", shaker(), bar, step, (0.24, 0.4)[step % 2])
        if step % 8 == 4:
            tr.put("wood", wood(520), bar, step, 0.6)

    # The groove comes back as the hole opens, stops dead for the joke, and tumbles into the stamp.
    up = bar + 1
    groove(tr, up, steps=6, busy=True, power=0.95)
    comp(tr, up, "Bbm9", [(0, 3), (3, 2)])
    walk(tr, up, [(0, 34, 3), (3, 46, 1), (4, 37, 1)])
    fill(tr, up, [14, 15], 0.6)
    tr.put("bass", bass(39, STEP), up, 14, 0.5)
    tr.put("bass", bass(31, STEP), up, 15, 0.5)
    tag(tr, bar + 2)
    fill(tr, bar + 2, [5, 6], 0.5)


def finale(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(), bar, 0, 1.0)
    for i, steps in enumerate((16, 8)):
        groove(tr, bar + i, steps=steps, busy=True, power=1.1)
        for half in range(steps // 8):
            chord = ("Ab69", "Dbmaj9", "Eb9")[2 * i + half]
            now = bar + i + half / 2
            comp(tr, now, chord, [(0, 3), (3, 2), (6, 2)], 1.15)
            notes = CHORDS[chord]
            tr.put(
                "pad", pad((*notes, *(n + 12 for n in notes)), BAR / 2, tone=1700, attack=0.02), now, 0, 1.0
            )
            for step in range(8):
                pitch = notes[(0, 2, 3, 1)[step % 4]] + 24
                tr.put("chip", chip(pitch, STEP, 0.25), now, step, 0.13 + 0.05 * (step % 3 == 0))
    # The end of BASSLINE and THEME, pulled forward by half a bar.
    line = [*BASSLINE[:6], (14, 41, 2), *[(s - 8, p, n) for s, p, n in BASSLINE if s >= 24]]
    lead = [*THEME[:7], *[(s - 8, p, n) for s, p, n in THEME if s >= 24]]
    walk(tr, bar, line, 1.1)
    tune(tr, bar, lead, gain=1.15, sparkle=1.2)
    for step, pitch, _ in lead:
        tr.put("bell", chime(pitch - 12, 0.7), bar, step, 0.25)
    # An answer in the gaps of the tune.
    tune(tr, bar, [(7, 75, 1), (14, 72, 1), (15, 75, 1), (22, 75, 1), (23, 77, 1)], gain=0.5)
    fill(tr, bar + 1, [5, 6, 7], 0.5)

    end, ring = bar + 1.5, 1.7 / STEP
    tr.kick(end, [0], 1.1)
    tr.put("low", thump(ROOTS["Ab69"], 1.4), end, 0, 0.9)
    tr.put("snare", snare(bright=tr.bright), end, 0, 0.5)
    comp(tr, end, "Ab69", [(0, ring)], 1.4)
    tr.put("bass", bass(ROOTS["Ab69"], 1.6), end, 0, 0.7)
    tr.put("mallet", mallet(80, 1.6), end, 0, 0.8)
    for i, pitch in enumerate((72, 75, 80, 84)):
        tr.put("bell", chime(pitch, 1.6), end, i, 0.3)


SCENES: dict[str, tuple[Callable[[Tracks, float], None], float]] = {
    "hook": (hook, 2.5),
    "play": (play, 3),
    "multiview": (multiview, 2.5),
    "multiplayer": (multiplayer, 3),
    "holes": (holes, 2.5),
    "finale": (finale, 2.5),
}

LEVELS = {"kick": 0.8, "snare": 0.85, "hats": 1.15, "low": 0.45, "wood": 0.45, "bass": 0.4}
LEVELS |= {"keys": 0.46, "pad": 0.4, "mallet": 0.62, "arp": 0.5, "bell": 0.4, "chip": 0.4}
BRIGHT_LEVELS = LEVELS | {"kick": 0.7, "snare": 0.78, "hats": 0.85, "low": 0.32, "bass": 0.36, "bell": 0.5}
DUCK = {"low": 0.2, "bass": 0.45, "keys": 0.4, "pad": 0.5, "arp": 0.25, "bell": 0.2, "mallet": 0.12}
ROOM = {
    "snare": 0.14,
    "wood": 0.3,
    "keys": 0.16,
    "pad": 0.25,
    "mallet": 0.2,
    "arp": 0.3,
    "bell": 0.5,
    "chip": 0.25,
}
ECHO = {"mallet": 0.3, "arp": 0.4, "bell": 0.4, "chip": 0.5, "wood": 0.2}
DRUMS = {"kick", "snare", "hats"}
VINYL = 0.05
RIDE_DB = {0: -1, 1: -0.5, 2: 0, 5.5: 0, 8: 1.5, 11: 0, 13.5: 0.8, 15: 0.5}
"""Fader moves, from the bar given. The lift at bar 13.5 comes from the arrangement first."""
MUFFLE = ((0, 1, 6000, 16_000), (11, 12, 5000, 14_000))
"""(from bar, to bar, from Hz, to Hz): the whole band heard through a door that opens."""
SORRY, PUSHED, LANDED = 19.664, 23.099, 24.049
SILENCES = ((SORRY, 11 * BAR), (PUSHED, LANDED), (13.5 * BAR - STEP, 13.5 * BAR))
"""Seconds between which the band is off, tails included, and only the vinyl keeps turning: after
"Sorry team", while the sheep hangs over the hole, and for one breath before the finale."""


@dataclass(frozen=True)
class Score:
    """What makes one film's music: its scenes in order, and the moves that `render` makes over them."""

    scenes: dict[str, tuple[Callable[[Tracks, float], None], float]]
    ride_db: dict[float, float]
    muffle: tuple[tuple[float, float, float, float], ...]
    silences: tuple[tuple[float, float], ...]
    bright: bool = False
    """A lighter hand and more air, in the band, the effects and the mastering."""

    @property
    def length(self) -> int:
        return samples(sum(bars for _, bars in self.scenes.values()) * BAR)


CARROT = Score(SCENES, RIDE_DB, MUFFLE, SILENCES, bright=True)


def sidechain(kicks: list[float], length: int, release: float = 0.2) -> Audio:
    """1 where the kick hits, easing to 0. Multiply by a depth to duck."""
    curve = np.zeros(length)
    shape = np.clip(1 - clock(release) / release, 0, 1) ** 1.6
    for time in kicks:
        at = samples(time)
        end = min(length, at + len(shape))
        curve[at:end] = np.maximum(curve[at:end], shape[: end - at])
    return np.asarray(ndimage.uniform_filter1d(curve, samples(0.004)))


def render(scenes: list[tuple[str, float]], score: Score = CARROT) -> Audio:
    """`scenes` is (id, bars) in film order."""
    if scenes != [(name, bars) for name, (_, bars) in score.scenes.items()]:
        raise ValueError(f"The timeline changed to {scenes}. Rearrange the scenes of its song to match.")
    length = score.length
    tracks, start = Tracks(length, bright=score.bright), 0.0
    for compose, bars in score.scenes.values():
        compose(tracks, start)
        start += bars

    levels = BRIGHT_LEVELS if score.bright else LEVELS
    pump = sidechain(tracks.kicks, length)[:, None]
    drums, band, room, echo = (np.zeros((length, 2)) for _ in range(4))
    for name, audio in tracks.buses.items():
        audio = audio * levels[name] * (1 - DUCK.get(name, 0) * pump)
        if name in DRUMS:
            drums += audio
        elif name in {"bass", "low"}:
            band += audio
        else:
            band += highpass(audio, 150, 1)
        room += ROOM.get(name, 0) * audio
        echo += ECHO.get(name, 0) * audio
    # Drums through a warm, slightly overloaded sampler; everything else to tape.
    drums = lowpass(np.tanh(1.3 * drums) / 1.3, 10_000)
    space = reverb(room, 1.8, tone=7000) if score.bright else reverb(room, 1.4)
    band = tape(np.tanh(0.9 * (band + (space + 0.7 * ping_pong(echo, 3 * STEP)) * (1 - 0.3 * pump))) / 0.9)
    mix = drums + band
    cutoff = np.full(length, np.log(18_000))
    for begin, end, low, high in score.muffle:
        part = slice(samples(begin * BAR), samples(end * BAR))
        cutoff[part] = np.linspace(np.log(low), np.log(high), part.stop - part.start)
    mix = sweep(mix, np.exp(ndimage.uniform_filter1d(cutoff, samples(0.01))), steps=12)

    gain = np.ones(length)
    for bar, level in score.ride_db.items():
        gain[samples(bar * BAR) :] = 10 ** (level / 20)
    gain = ndimage.uniform_filter1d(gain, samples(0.01))
    ramp = samples(0.012)
    for off, on in score.silences:
        at = samples(off)
        gain[at - ramp : at] *= np.linspace(1, 0, ramp)
        gain[at : samples(on)] = 0
    return mix * gain[:, None] + VINYL * vinyl(length / SR)
