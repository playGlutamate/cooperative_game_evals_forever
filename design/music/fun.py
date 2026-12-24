"""The "Is it fun?" theme: G minor, 128 BPM, 32 bars, exactly 60 seconds. One function per scene of that trailer.

The band is the one from song.py. The film asks one question, and so does the tune: ASK climbs D, F
and stops on A, one half step short of home. The six moments that the judge finds climb to that same
A. ANSWER is the same three notes with the last one a half step higher, on B flat. It is first heard
when the improvement is merged.
"""

import numpy as np
from drums import hat, shaker, snare, thump, wood
from song import BAR, STEP, Note, Score, Tracks, comp, fill, groove, tune, walk
from synth import Audio, bandpass, clock, noise, sweep
from voices import bass, chime, chip, mallet, pad

Gm9 = (53, 57, 58, 62)
Ebmaj9 = (53, 55, 58, 62)
Bb69 = (50, 53, 55, 60)
F9 = (51, 55, 57, 60)
Cm9 = (51, 55, 58, 62)
D7alt = (54, 60, 63, 70)
LOOP = (Gm9, Ebmaj9, Bb69, F9)
"""Half a bar each, under THEME."""
ROOTS = {Gm9: 31, Ebmaj9: 39, Bb69: 34, F9: 29, Cm9: 36, D7alt: 38}

ASK: list[Note] = [(0, 74, 3), (3, 77, 3), (6, 81, 5)]
ANSWER: list[Note] = [(0, 74, 3), (3, 77, 3), (6, 82, 6)]
THEME: list[Note] = [
    *[(0, 74, 3), (3, 77, 3), (6, 81, 2), (8, 79, 3), (11, 77, 3), (14, 74, 2)],
    *[(16, 72, 3), (19, 74, 3), (22, 77, 2), (24, 75, 3), (27, 72, 3), (30, 69, 2)],
]
"""ASK goes on in threes against the beat, and falls back to where it began."""
BASSLINE: list[Note] = [
    *[(0, 31, 3), (3, 43, 1), (6, 38, 2), (8, 39, 3), (11, 46, 1), (13, 43, 1), (14, 36, 2)],
    *[(16, 34, 3), (19, 46, 1), (22, 41, 2), (24, 29, 3), (27, 41, 1), (29, 33, 1), (30, 30, 2)],
]
"""Under THEME and LOOP. The last F sharp leans back into G."""
LIGHTS = (70, 72, 74, 77, 79, 81)
"""One note for each moment that lights up."""


def wind(seconds: float, seed: int) -> Audio:
    """Air in a valley: it swells twice and is gone."""
    x = clock(seconds) / seconds
    swell = np.sin(np.pi * x) * (0.7 + 0.3 * np.sin(4 * np.pi * x))
    air = sweep(noise(seconds, seed), 260 + 900 * swell**2, resonance=0.5, steps=8)
    return bandpass(air, 160, 2600) * swell[:, None]


def wide(chord: tuple[int, ...]) -> tuple[int, ...]:
    return (*chord, *(n + 12 for n in chord[1:]))


def half(tr: Tracks, bar: float, chord: tuple[int, ...], *, gain: float = 1.0) -> None:
    """Half a bar of chord and bass, with a fifth to walk on."""
    root = ROOTS[chord]
    comp(tr, bar, chord, [(0, 3), (3, 3), (6, 2)], gain)
    walk(tr, bar, [(0, root, 3), (3, root + 12 if root < 34 else root + 7, 1), (6, root, 2)], gain)


def ripple(
    tr: Tracks, bar: float, chord: tuple[int, ...], *, steps: range = range(8), gain: float = 0.35
) -> None:
    """Sixteenths up and down a chord, thrown from ear to ear."""
    notes = (*(n + 12 for n in chord), chord[1] + 24)
    for step in steps:
        pitch = notes[(0, 2, 3, 1, 4, 3, 2, 1)[step % 8]]
        side = np.array([1.0, 0.45]) if step % 2 else np.array([0.45, 1.0])
        tr.put("arp", mallet(pitch, STEP * 1.4) * side, bar, step, gain)


def bells(tr: Tracks, bar: float, notes: list[Note], gain: float) -> None:
    for step, pitch, _ in notes:
        tr.put("bell", chime(pitch, 1.0), bar, step, gain)


def hook(tr: Tracks, bar: float) -> None:
    """Air, and one chord for the world. The band says nothing until the question."""
    tr.put("pad", wind(3.9, 51), bar, 0, 1.6)
    tr.put("pad", pad(wide(Gm9), BAR, tone=900, attack=0.02), bar, 0, 1.0)
    tr.put("pad", pad(wide(Ebmaj9), BAR * 0.95, tone=1100, attack=0.1), bar + 1, 0, 1.0)
    comp(tr, bar, Gm9, [(0, 14)], 0.9)
    comp(tr, bar + 1, Ebmaj9, [(0, 12)], 0.8)
    for step, pitch in ((6, 86), (11, 81), (22, 82), (27, 77)):
        tr.put("bell", chime(pitch, 1.6), bar, step, 0.3)

    ask = bar + 2
    tr.put("low", thump(ROOTS[Gm9], 1.2), ask, 0, 1.0)
    tr.put("pad", pad(wide(Gm9), BAR, tone=1200, attack=0.02), ask, 0, 0.8)
    tr.kick(ask, [0, 10], 0.9)
    tr.put("snare", snare(), ask, 12, 0.5)
    comp(tr, ask, Gm9, [(0, 6), (10, 5)], 1.1)
    walk(tr, ask, [(0, 31, 6), (10, 31, 3), (14, 33, 2)])
    tune(tr, ask, ASK, gain=1.1, sparkle=0.8)
    bells(tr, ask, ASK, 0.3)
    for step in range(8, 16):
        tr.put("hats", shaker(), ask, step, (0.2, 0.32)[step % 2])
    groove(tr, ask + 1, power=0.75)
    half(tr, ask + 1, Cm9, gain=0.9)
    half(tr, ask + 1.5, D7alt, gain=0.9)
    tune(tr, ask + 1, [(4, 79, 2), (7, 77, 1), (8, 75, 3), (12, 72, 2)], gain=0.8)


def prompt(tr: Tracks, bar: float) -> None:
    """Room for the keystrokes. Once the prompt is sent, everything starts to move."""
    tr.put("low", thump(ROOTS[Gm9]), bar, 0, 0.5)
    for i, chord in enumerate((Gm9, Ebmaj9, Bb69, F9)):
        now = bar + i / 2
        comp(tr, now, chord, [(0, 5), (6, 2)], 0.85)
        walk(tr, now, [(0, ROOTS[chord], 5), (6, ROOTS[chord] + 7, 2)], 0.85)
        tr.kick(now, [0], 0.7)
        tr.put("wood", wood(560), now, 4, 0.55)
        for step in range(8):
            tr.put("hats", shaker(), now, step, (0.16, 0.28)[step % 2])
    tune(tr, bar + 1, [(6, 77, 2), (11, 75, 1), (12, 72, 3)], gain=0.7)

    sent = bar + 2
    tr.put("low", thump(ROOTS[Cm9]), sent, 0, 0.7)
    groove(tr, sent, power=0.85)
    half(tr, sent, Cm9)
    half(tr, sent + 0.5, Ebmaj9)
    for i, chord in enumerate((Cm9, Ebmaj9, F9)):
        ripple(tr, sent + i / 2, chord, gain=0.26 + 0.08 * i)
    tr.put("pad", pad(wide(F9), BAR / 2, tone=1500), sent + 1, 0, 0.9)
    groove(tr, sent + 1, steps=7, busy=True, power=0.85)
    half(tr, sent + 1, F9)
    fill(tr, sent + 1, [4, 5, 6, 7], 0.45)


def play(tr: Tracks, bar: float) -> None:
    """One player and the tune, then all of them."""
    tr.put("low", thump(ROOTS[Gm9]), bar, 0, 0.8)
    for turn in range(2):
        now = bar + 2 * turn
        for i, chord in enumerate(LOOP):
            comp(tr, now + i / 2, chord, [(0, 3), (3, 3), (6, 2)], 1 + 0.1 * turn)
            if turn:
                ripple(tr, now + i / 2, chord, gain=0.34)
        groove(tr, now, power=0.92 + 0.08 * turn, busy=True)
        groove(tr, now + 1, power=0.95 + 0.08 * turn, busy=True)
        walk(tr, now, BASSLINE)
        tune(tr, now, THEME, gain=1 + 0.05 * turn, sparkle=0.5 + 0.5 * turn)
    tr.put("low", thump(ROOTS[Gm9]), bar + 2, 0, 0.7)
    fill(tr, bar + 1, [14, 15], 0.4)


def aloud(tr: Tracks, bar: float) -> None:
    """Somebody is talking: a pulse, a pad and long chords. Each quote gets a chord of its own."""
    for i, chord in enumerate((Ebmaj9, Bb69, Cm9, D7alt)):
        now = bar + i
        tr.put("pad", pad(wide(chord), BAR, tone=1000, attack=0.02), now, 0, 1.0)
        comp(tr, now, chord, [(0, 9), (11, 4)], 0.95)
        walk(tr, now, [(0, ROOTS[chord], 9), (11, ROOTS[chord] + 7, 3)], 0.8)
        tr.kick(now, [0, 11], 0.6)
        for step in range(16):
            tr.put("hats", shaker(), now, step, (0.1, 0.2)[step % 2])
        tr.put("wood", wood(520), now, 8, 0.5)
        tr.put("bell", chime(chord[3] + 24, 1.4), now, 6, 0.16)
    tr.put("low", thump(ROOTS[Ebmaj9]), bar, 0, 0.6)
    tr.put("low", thump(ROOTS[Cm9]), bar + 2, 0, 0.6)
    tune(tr, bar + 1, [(6, 77, 3), (9, 74, 3), (12, 72, 4)], gain=0.55)
    fill(tr, bar + 3, [13, 14, 15], 0.35)


def judge(tr: Tracks, bar: float) -> None:
    """A clock and a careful bass while it reads. Then a note for each moment, over a groove that fills up."""
    tr.put("low", thump(ROOTS[Gm9]), bar, 0, 0.6)
    groove(tr, bar, power=0.8)
    half(tr, bar, Gm9)
    half(tr, bar + 0.5, Ebmaj9)
    for step in range(0, 16, 2):
        tr.put("wood", wood(1000 if step % 4 else 760), bar, step, 0.45)

    chords = (Gm9, Ebmaj9, Bb69, F9, Cm9, D7alt)
    for i, (chord, pitch) in enumerate(zip(chords, LIGHTS, strict=True)):
        now = bar + 1 + i / 2
        groove(tr, now, steps=8, power=0.82 + 0.04 * i, busy=i > 1)
        half(tr, now, chord, gain=1 + 0.03 * i)
        tr.put("bell", chime(pitch, 1.5), now, 0, 0.7)
        tr.put("mallet", mallet(pitch, STEP * 6), now, 0, 0.65)
        tr.put("chip", chip(pitch + 12, STEP * 2), now, 0, 0.3)
        for echo in LIGHTS[:i]:  # The moments found so far answer, quietly.
            tr.put("arp", mallet(echo, STEP * 1.5), now, 2 + LIGHTS.index(echo), 0.3)
    last = bar + 4
    groove(tr, last, steps=8, busy=True)
    comp(tr, last, D7alt, [(0, 3), (3, 3), (6, 2)], 1.1)
    walk(tr, last, [(0, 38, 3), (3, 45, 1), (4, 42, 2), (6, 40, 2)])
    tune(tr, last, [(0, 81, 3), (3, 78, 3), (6, 75, 2)], sparkle=0.6)
    fill(tr, last, [5, 6, 7], 0.45)


def improve(tr: Tracks, bar: float) -> None:
    """A held breath: the drums are gone, one soft tick keeps time, and the chord does not resolve."""
    tr.put("low", thump(ROOTS[Ebmaj9], 1.2), bar, 0, 0.8)
    for i, (chord, bars) in enumerate(((Ebmaj9, 1.0), (Cm9, 1.0), (F9, 1.5))):
        now = bar + i
        tr.put("pad", pad(wide(chord), bars * BAR, tone=1000 + 250 * i, attack=0.03), now, 0, 1.25)
        comp(tr, now, chord, [(0, 12)], 1.0)
        tr.put("bass", bass(ROOTS[chord], bars * BAR * 0.95), now, 0, 0.55)
    tr.put("hats", hat(), bar, 0, 0.5)
    for step in range(0, 56, 4):
        tr.put("wood", wood(760), bar, step, 0.3 + 0.004 * step + 0.5 * (step == 0))
    # ASK in pieces, slowly, as if somebody were working it out.
    for step, pitch, _ in (
        (4, 74, 0),
        (10, 77, 0),
        (20, 74, 0),
        (26, 79, 0),
        (36, 74, 0),
        (42, 77, 0),
        (48, 81, 0),
    ):
        tr.put("mallet", mallet(pitch, STEP * 6), bar, step, 0.42)
        tr.put("bell", chime(pitch, 1.4), bar, step, 0.22)
    for step in range(40, 56):
        tr.put("hats", shaker(), bar, step, 0.012 * (step - 38))


def land(tr: Tracks, bar: float) -> None:
    """The change goes in, line by line, and the tune finally gets home."""
    tr.put("low", thump(ROOTS[Cm9]), bar, 0, 0.7)
    for i, chord in enumerate((Cm9, Ebmaj9, F9, F9)):
        now = bar + i / 2
        end = 7 if i == 3 else 8
        tr.kick(now, [0, 4] if i < 3 else [0, 2, 4], 0.8 + 0.05 * i)
        comp(tr, now, chord, [(0, 3), (3, 3), *([(6, 2)] if i < 3 else [])], 0.95 + 0.05 * i)
        root = ROOTS[chord]
        walk(tr, now, [(0, root, 3), (3, root, 3), *([(6, root + 7, 2)] if i < 3 else [])])
        ripple(tr, now, chord, steps=range(end), gain=0.3 + 0.07 * i)
        tr.put("pad", pad(wide(chord), end * STEP, tone=900 + 350 * i), now, 0, 0.8)
        for step in range(end):
            tr.put("hats", hat(), now, step, 0.22 + 0.06 * i)
            if step % 8 == 4:
                tr.put("snare", snare(), now, step, 0.55 + 0.08 * i)
    fill(tr, bar + 1.5, [2, 3, 5, 6], 0.55)

    home = bar + 2
    tr.put("low", thump(ROOTS[Bb69], 1.2), home, 0, 1.0)
    groove(tr, home, busy=True, power=1.1)
    comp(tr, home, Bb69, [(0, 5), (6, 2)], 1.3)
    comp(tr, home + 0.5, F9, [(0, 3), (3, 3), (6, 2)], 1.15)
    tr.put("pad", pad(wide(Bb69), BAR / 2, tone=1900, attack=0.01), home, 0, 1.0)
    tr.put("pad", pad(wide(F9), BAR / 2, tone=1700, attack=0.05), home, 8, 0.9)
    walk(
        tr,
        home,
        [(0, 34, 3), (3, 46, 1), (6, 41, 2), (8, 29, 3), (11, 41, 1), (13, 33, 1), (14, 30, 2)],
        1.05,
    )
    tune(tr, home, ANSWER, gain=1.25, sparkle=1.3)
    bells(tr, home, ANSWER, 0.4)
    tune(tr, home, [(12, 81, 1), (13, 79, 1), (14, 77, 2)], gain=0.8, sparkle=0.6)


def again(tr: Tracks, bar: float) -> None:
    """The same game and the same tune, with everything the film has found out."""
    tr.put("low", thump(ROOTS[Gm9]), bar, 0, 0.9)
    for i, chord in enumerate((*LOOP, Cm9, F9)):
        now = bar + i / 2
        groove(tr, now, steps=8, busy=True, power=1.1)
        comp(tr, now, chord, [(0, 3), (3, 3), (6, 2)], 1.15)
        tr.put("pad", pad(wide(chord), BAR / 2, tone=1700, attack=0.02), now, 0, 0.95)
        ripple(tr, now, chord, gain=0.36)
    walk(tr, bar, BASSLINE, 1.1)
    walk(
        tr,
        bar + 2,
        [(0, 36, 3), (3, 43, 1), (6, 39, 2), (8, 29, 3), (11, 41, 1), (12, 31, 2), (14, 33, 2)],
        1.1,
    )
    tune(tr, bar, THEME, gain=1.15, sparkle=1.2)
    bells(tr, bar, [(s, p - 12, n) for s, p, n in THEME], 0.25)
    tune(
        tr,
        bar + 2,
        [(0, 74, 3), (3, 75, 3), (6, 79, 2), (8, 81, 3), (11, 79, 3), (14, 77, 2)],
        gain=1.15,
        sparkle=1.2,
    )
    fill(tr, bar + 1, [14, 15], 0.4)
    fill(tr, bar + 2, [13, 14, 15], 0.5)


def end(tr: Tracks, bar: float) -> None:
    """Home, and it rings. The question comes once more, for the viewer, and is answered softly."""
    ring = 2.4 * BAR
    tr.kick(bar, [0], 1.0)
    tr.put("low", thump(ROOTS[Bb69], 1.5), bar, 0, 1.0)
    tr.put("snare", snare(), bar, 0, 0.4)
    comp(tr, bar, Bb69, [(0, ring / STEP)], 1.4)
    tr.put(
        "pad",
        pad(wide(Bb69), ring, tone=1300, attack=0.02) * np.linspace(1, 0.35, len(clock(ring)))[:, None],
        bar,
    )
    tr.put("bass", bass(ROOTS[Bb69], 2.6), bar, 0, 0.7)
    tr.put("mallet", mallet(82, 1.6), bar, 0, 0.8)
    for i, pitch in enumerate((70, 74, 77, 79, 84)):
        tr.put("bell", chime(pitch, 2.2), bar, i, 0.32)
    for step, pitch in ((16, 74), (19, 77), (22, 82)):
        tr.put("mallet", mallet(pitch, 0.9), bar, step, 0.5)
        tr.put("bell", chime(pitch, 1.6), bar, step, 0.3)


SCORE = Score(
    scenes={
        "hook": (hook, 4),
        "prompt": (prompt, 3.5),
        "play": (play, 4),
        "aloud": (aloud, 4),
        "judge": (judge, 4.5),
        "improve": (improve, 3.5),
        "land": (land, 3),
        "again": (again, 3),
        "end": (end, 2.5),
    },
    ride_db={0: 1, 2: 0, 4: -0.5, 7.5: 0.3, 11.5: 0.5, 15.5: 0, 20: -0.5, 23.5: 0, 25.5: 1, 29.5: 0.5},
    muffle=((4, 7.5, 3200, 13_000), (20, 23.5, 3000, 9000)),
    silences=((2 * BAR - STEP, 2 * BAR), (7.5 * BAR - STEP, 7.5 * BAR), (25.5 * BAR - STEP, 25.5 * BAR)),
)
"""The band stops three times, for a sixteenth: before the question, the first game and the merge."""
