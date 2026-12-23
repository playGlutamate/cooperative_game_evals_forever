"""The theme: F minor, 128 BPM, 16 bars. One function per scene of the trailer.

Late-night two-step: electric piano, a round bass that keeps moving, dusty swung drums, and a muted mallet for
the hook, which leans, returns and drops a sixth (Ab G Ab, down to C).

Four scenes last two and a half bars, and the odd half bar is never filler. In the first it is the question.
In the tests it is TAG, the hook turned upside down so that it climbs home: the sound of PASSED.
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
    *[(0, 29, 3), (3, 41, 1), (6, 36, 2), (8, 37, 3), (11, 41, 1), (13, 44, 1), (14, 34, 2)],
    *[(16, 32, 3), (19, 44, 1), (22, 39, 1), (23, 37, 1), (24, 39, 3), (27, 43, 1), (29, 39, 1), (30, 28, 2)],
]
"""Under THEME and LOOP. It walks into every change, and the last E leans back into F."""
CHORDS = {
    "Fm11": (51, 56, 58, 60),
    "Dbmaj9": (53, 56, 60, 63),
    "Ab69": (53, 58, 60, 63),
    "Eb9": (55, 58, 61, 65),
    "Bbm9": (49, 53, 56, 60),
    "C7alt": (52, 58, 63, 68),
}
ROOTS = {"Fm11": 29, "Dbmaj9": 37, "Ab69": 32, "Eb9": 39, "Bbm9": 34, "C7alt": 36}
LOOP = ("Fm11", "Dbmaj9", "Ab69", "Eb9")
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
            sound = keys(pitch, length * STEP - 0.004 * i, touch=0.75 if n == 0 else 0.5)
            silent = np.zeros((samples(0.004 * i), 2))
            tr.put("keys", np.concatenate([silent, sound]), bar, step, gain * (0.5 if n == 0 else 0.38))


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
            tr.put("snare", snare(), bar, step, 0.8 * power)
        if busy and step in (7, 9, 15):
            tr.put("snare", snare(0.1, seed=9), bar, step, 0.16 * power)
        tr.put("hats", hat(), bar, step, (0.3, 0.2, 0.5, 0.26)[step % 4] * power)
        if step % 4 == 2:
            tr.put("hats", hat(0.14, 0.045), bar, step, 0.34 * power)
        if busy:
            tr.put("hats", shaker(), bar, step, (0.2, 0.34)[step % 2] * power)


def fill(tr: Tracks, bar: float, steps: list[float], gain: float = 0.5) -> None:
    """A few loose snare hits instead of a roll."""
    for i, step in enumerate(steps):
        tr.put("snare", snare(0.14, seed=20 + i), bar, step, gain * (0.6 + 0.4 * (i + 1) / len(steps)))


def tag(tr: Tracks, bar: float) -> None:
    """Passed: half a bar, one warm chord, and the tune climbs home."""
    groove(tr, bar, steps=8, power=0.95, busy=True)
    comp(tr, bar, "Ab69", [(0, 5), (6, 2)], 1.1)
    walk(tr, bar, [(0, 32, 3), (3, 44, 1), (6, 39, 2)])
    tune(tr, bar, TAG, sparkle=1)


def hook(tr: Tracks, bar: float) -> None:
    for i in range(2):
        groove(tr, bar + i, power=0.9, busy=i == 1)
    for i, chord in enumerate(("Fm11", "Fm11", "Dbmaj9", "Eb9")):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar, [(0, 29, 5), (6, 29, 2), (8, 29, 3), (11, 41, 1), (14, 34, 2)], 0.85)
    walk(tr, bar + 1, [(0, 37, 5), (6, 41, 2), (8, 39, 5), (13, 43, 1), (14, 39, 1)], 0.85)
    tune(tr, bar, [*THEME[:4], *[(s + 8, p, n) for s, p, n in THEME[:3]]])
    tune(tr, bar + 1, [(s - 8, p, n) for s, p, n in THEME[4:7]])
    for i, pitch in enumerate((67, 70, 75, 79)):
        tr.put("chip", chip(pitch, STEP * 1.5), bar + 1, 8 + i * 2, 0.3)
    # Everything stops for the question. Two dry chords, and the second is left hanging.
    for step, length, chord in ((0, 1.6, "Fm11"), (2, 3.5, "C7alt")):
        comp(tr, bar + 2, chord, [(step, length)], 0.75)
        tr.put("bass", bass(ROOTS[chord], length * STEP), bar + 2, step, 0.35)
        tr.put("wood", wood(620), bar + 2, step, 0.35)


def play(tr: Tracks, bar: float) -> None:
    """Three bars that never stop: losing is one more thing that happens on the way."""
    tr.put("low", thump(), bar, 0, 0.7)
    for i in range(3):
        groove(tr, bar + i, busy=True)
    for i, chord in enumerate(LOOP):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar, [*BASSLINE[:-1], (30, 33, 2)])
    tune(tr, bar, THEME, sparkle=1)
    fill(tr, bar + 1, [14, 15], 0.4)

    # The win lands on the second beat, so TAG starts there and the drums stay where they are.
    home = bar + 2
    comp(tr, home, "Bbm9", [(0, 2)])
    comp(tr, home, "Eb9", [(2, 2)])
    comp(tr, home, "Ab69", [(4, 5), (10, 2)], 1.15)
    walk(tr, home, [(0, 34, 2), (2, 39, 2), (4, 32, 3), (7, 44, 1), (10, 39, 2), (12, 32, 2), (14, 36, 2)])
    # From there it opens up: a kick under the chord, bells on the tune, and a run into the next scene.
    won = [(4 + step, pitch, length) for step, pitch, length in TAG]
    tune(tr, home, won, gain=1.05, sparkle=1.2)
    tune(tr, home, [(13, 82, 1), (14, 84, 2)], gain=0.6, sparkle=0.6)
    for step, pitch, _ in won:
        tr.put("bell", chime(pitch, 0.7), home, step, 0.2)
    tr.kick(home, [4, 12], 0.85)
    notes = CHORDS["Ab69"]
    rich = (*notes, *(n + 12 for n in notes))
    tr.put("pad", pad(rich, 0.75 * BAR, tone=1500, attack=0.02), home, 4, 0.6)
    fill(tr, home, [13, 14, 15], 0.4)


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
        tr.put("snare", snare(), bar + i, 8, 0.65)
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
            chord = ("Fm11", "Dbmaj9", "Eb9")[2 * i + half]
            now = bar + i + half / 2
            comp(tr, now, chord, [(0, 3), (3, 2), (6, 2)], 1.15)
            notes = CHORDS[chord]
            tr.put(
                "pad", pad((*notes, *(n + 12 for n in notes)), BAR / 2, tone=1700, attack=0.02), now, 0, 1.0
            )
            for step in range(8):
                pitch = notes[(0, 2, 3, 1)[step % 4]] + 24
                tr.put("chip", chip(pitch, STEP, 0.25), now, step, 0.13 + 0.05 * (step % 3 == 0))
    # THEME and BASSLINE without their third half bar, so that the last chord comes sooner.
    line = [*BASSLINE[:6], (14, 41, 2), (16, 39, 3), (19, 43, 1), (21, 39, 1), (22, 31, 2)]
    lead = [*THEME[:7], *[(step - 8, pitch, length) for step, pitch, length in THEME if step >= 24]]
    walk(tr, bar, line, 1.1)
    tune(tr, bar, lead, gain=1.15, sparkle=1.2)
    for step, pitch, _ in lead:
        tr.put("bell", chime(pitch - 12, 0.7), bar, step, 0.25)
    # An answer in the gaps of the tune.
    tune(tr, bar, [(7, 75, 1), (14, 72, 1), (15, 75, 1), (22, 75, 1), (23, 77, 1)], gain=0.5)
    fill(tr, bar + 1, [5, 6, 7], 0.55)

    end, ring = bar + 1.5, 1.7 / STEP
    tr.kick(end, [0], 1.1)
    tr.put("low", thump(ROOTS["Ab69"], 1.4), end, 0, 0.9)
    tr.put("snare", snare(), end, 0, 0.5)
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
RIDE_DB = {0: -1, 1: -0.5, 2: 0, 2.5: 0.5, 5.5: 0, 8: 1.5, 11: 0, 13.5: 1.2, 15: 0.5}
"""Fader moves, from the bar given. The lifts at bars 2.5 and 13.5 come from the arrangement first."""
MUFFLE = ((0, 1.5, 2600, 9000), (11, 12, 2600, 7000))
"""(from bar, to bar, from Hz, to Hz): the whole band heard through a door that opens."""
SILENCES = (
    (2.5 * BAR - STEP, 2.5 * BAR),
    (19.6645, 11 * BAR),
    (23.0975, 24.0475),
    (13.5 * BAR - STEP, 13.5 * BAR),
)
"""Seconds between which the band is off, tails included, and only the vinyl keeps turning: before each
big drop, after "Sorry team", and while the sheep hangs over the hole. Never during `play`."""


@dataclass(frozen=True)
class Score:
    """What makes one film's music: its scenes in order, and the moves that `render` makes over them."""

    scenes: dict[str, tuple[Callable[[Tracks, float], None], float]]
    ride_db: dict[float, float]
    muffle: tuple[tuple[float, float, float, float], ...]
    silences: tuple[tuple[float, float], ...]

    @property
    def length(self) -> int:
        return samples(sum(bars for _, bars in self.scenes.values()) * BAR)


CARROT = Score(SCENES, RIDE_DB, MUFFLE, SILENCES)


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
    tracks, start = Tracks(length), 0.0
    for compose, bars in score.scenes.values():
        compose(tracks, start)
        start += bars

    pump = sidechain(tracks.kicks, length)[:, None]
    drums, band, room, echo = (np.zeros((length, 2)) for _ in range(4))
    for name, audio in tracks.buses.items():
        audio = audio * LEVELS[name] * (1 - DUCK.get(name, 0) * pump)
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
    band = tape(
        np.tanh(0.9 * (band + (reverb(room, 1.4) + 0.7 * ping_pong(echo, 3 * STEP)) * (1 - 0.3 * pump))) / 0.9
    )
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
