"""The Dendrology Battle theme: D minor, 128 BPM, 22.5 bars. One function per scene of that trailer.

The band is the one from song.py. The key is not free: the game's own first second, which plays bare in
`sound`, is an F chord. So the song leans on D minor and every PASSED resolves to F, where the game itself
begins.

LEAVES, six bells coming down, is Gold Leaves, the big hit. It falls three times, when the picture shows it.
"""

from drums import hat, shaker, snare, thump, wood
from song import (
    BAR,
    BEAT,
    STEP,
    Note,
    Score,
    Tracks,
    comp,
    fill,
    groove,
    tune,
    walk,
)
from synth import stereo
from voices import bass, chime, chip, mallet, pad

Dm11 = (48, 53, 55, 57)
Bbmaj9 = (50, 53, 57, 60)
F69 = (50, 55, 57, 60)
C9 = (52, 55, 58, 62)
Gm9 = (46, 50, 53, 57)
A7alt = (49, 55, 60, 65)
LOOP = (Dm11, Bbmaj9, F69, C9)
"""Half a bar each, under THEME."""
ROOTS = {Dm11: 38, Bbmaj9: 34, F69: 29, C9: 36, Gm9: 31, A7alt: 33}

THEME: list[Note] = [
    *[(0, 74, 2), (2, 77, 1), (3, 81, 3), (6, 79, 2), (8, 77, 2), (10, 76, 1), (11, 77, 3), (14, 72, 2)],
    *[(16, 74, 2), (18, 77, 1), (19, 79, 3), (22, 77, 2), (24, 72, 2), (26, 74, 2), (28, 81, 4)],
]
"""It grows: up a fifth from the root, a step back, and up again."""
TAG: list[Note] = [(0, 72, 2), (2, 74, 1), (3, 77, 3), (6, 81, 2)]
BASSLINE: list[Note] = [
    *[(0, 38, 3), (3, 38, 1), (6, 33, 2), (8, 34, 3), (11, 41, 1), (13, 38, 1), (14, 34, 2)],
    *[(16, 29, 3), (19, 41, 1), (22, 36, 2), (24, 36, 3), (27, 40, 1), (29, 36, 1), (30, 33, 2)],
]
LEAVES = (86, 84, 81, 79, 77, 74)


def tag(tr: Tracks, bar: float, *, steps: int = 8) -> None:
    """Passed: one warm F chord, and the tune climbs home."""
    groove(tr, bar, steps=steps, power=0.95, busy=True)
    comp(tr, bar, F69, [(0, 5), (6, 2)], 1.1)
    walk(tr, bar, [(0, 29, 3), (3, 41, 1), (6, 36, 2)])
    tune(tr, bar, TAG, sparkle=1)


def leaves(tr: Tracks, bar: float, start: float, end: float) -> None:
    """Gold Leaves from step `start`, gathering speed towards the hit on `end`."""
    for i, pitch in enumerate((*LEAVES, *LEAVES[1:])):
        step = round(start + (end - start) * (i / 11) ** 0.8)
        tr.put("bell", chime(pitch - 12 * (i > 5), 0.8), bar, step, 0.34 + 0.02 * i)


def ticks(tr: Tracks, bar: float, steps: range, gain: float = 0.35) -> None:
    for step in steps:
        tr.put("wood", wood(1000 if step % 4 else 760), bar, step, gain)


def intro(tr: Tracks, bar: float) -> None:
    for i in range(2):
        groove(tr, bar + i, power=0.9, busy=i == 1)
    for i, chord in enumerate(LOOP):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar, BASSLINE, 0.9)
    tune(tr, bar, THEME[:-1])
    tr.put("low", thump(ROOTS[F69]), bar + 1, 0, 0.5)
    # Everything stops for the title. Two dry chords, and the second is left hanging.
    for beat, chord in enumerate((Dm11, A7alt)):
        comp(tr, bar + 2, chord, [(beat * 4, 2.6)], 0.75)
        tr.put("bass", bass(ROOTS[chord], 2 * STEP), bar + 2, beat * 4, 0.35)
        tr.put("wood", wood(620), bar + 2, beat * 4, 0.35)


def blind(tr: Tracks, bar: float) -> None:
    """Heard through a closed door until ROOT, on beat 5, opens it."""
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.7)
    groove(tr, bar, power=0.8)
    comp(tr, bar, Dm11, [(0, 5), (6, 2)])
    comp(tr, bar + 0.5, Gm9, [(0, 5), (6, 2)])
    walk(tr, bar, [(0, 38, 3), (6, 38, 2), (8, 31, 3), (11, 43, 1), (14, 33, 2)])
    tune(tr, bar, [(0, 74, 2), (2, 77, 1), (3, 81, 3), (6, 79, 2)], gain=0.7)
    comp(tr, bar + 1, Bbmaj9, [(0, 4)], 0.9)
    tr.put("bass", bass(34, 3 * STEP), bar + 1, 0, 0.6)
    ticks(tr, bar + 1, range(0, 4, 2))
    groove(tr, bar + 1.25, steps=8, power=0.95, busy=True)
    comp(tr, bar + 1.25, C9, [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar + 1.25, [(0, 36, 3), (3, 40, 1), (6, 36, 2)])
    leaves(tr, bar + 1, 5, 12)
    tr.put("low", thump(ROOTS[C9]), bar + 1, 12, 0.9)
    fill(tr, bar + 1, [13, 14, 15], 0.5)
    tag(tr, bar + 2)


def eyes(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.7)
    # Two players, one in each ear, on the same figure.
    for step in range(28):
        pitch = (69, 74, 72, 74, 65, 74, 69, 72)[step // 2 % 8]
        sound = mallet(pitch, STEP * 1.5).mean(axis=1)
        tr.put("arp", stereo(sound, -0.6 if step % 2 == 0 else 0.6), bar, step, 0.3)
    groove(tr, bar, steps=14, power=0.95)
    comp(tr, bar, Dm11, [(0, 2), (3, 2), (6, 2)], 0.9)
    comp(tr, bar + 0.5, Bbmaj9, [(0, 2), (3, 2)], 0.9)
    walk(tr, bar, [(0, 38, 2), (3, 38, 1), (6, 33, 2), (8, 34, 2), (11, 41, 1)])
    # The choice: the drums drop out, the leaves come down, and both hits land on beat 7.
    tr.put("pad", pad((*Gm9, 65), 3.4 * BEAT, tone=1300), bar, 14, 1.0)
    tr.put("bass", bass(31, 3 * BEAT), bar, 14, 0.5)
    ticks(tr, bar + 1, range(0, 10, 2), 0.3)
    leaves(tr, bar + 1, 2, 12)
    tr.put("low", thump(ROOTS[Gm9], 0.45), bar + 1, 12, 1.0)
    # The rest of the battle goes by in two beats.
    rush = bar + 2
    tr.kick(rush, [0, 2, 4, 6], 0.95)
    for step in range(8):
        tr.put("hats", hat(), rush, step, 0.45)
        tr.put("arp", mallet((57, 62, 65, 69, 62, 65, 69, 74)[step], STEP), rush, step, 0.5)
    walk(tr, rush, [(0, 33, 2), (2, 33, 2), (4, 36, 2), (6, 28, 1)])
    comp(tr, rush, A7alt, [(0, 2)], 0.9)
    fill(tr, rush, [4, 5, 6], 0.5)
    tr.put("low", thump(ROOTS[F69], 0.6), rush + 0.5, 0, 0.8)
    tag(tr, rush + 0.5)


def sound(tr: Tracks, bar: float) -> None:
    """The band writes along, then leaves the room to the game."""
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.6)
    comp(tr, bar, Dm11, [(0, 7), (10, 4)])
    walk(tr, bar, [(0, 38, 6), (10, 38, 1), (11, 36, 2)], 0.85)
    for step in range(16):
        tr.put("hats", shaker(), bar, step, (0.24, 0.4)[step % 2])
        if step % 8 == 4:
            tr.put("wood", wood(520), bar, step, 0.6)
    tune(tr, bar, [(2, 81, 2), (4, 79, 2), (7, 77, 2), (10, 76, 1), (11, 74, 2)], gain=0.7)
    up = bar + 0.875
    groove(tr, up, steps=8, busy=True, power=0.95)
    comp(tr, up, Bbmaj9, [(0, 3), (3, 2)])
    walk(tr, up, [(0, 34, 3), (3, 41, 1), (4, 33, 2), (6, 36, 2)])
    for step in range(8):
        tr.put("chip", chip((62, 65, 69, 72, 65, 69, 72, 76)[step], STEP), up, step, 0.35)
    tag(tr, bar + 2)


def scan(tr: Tracks, bar: float, chord: tuple[int, ...], figure: tuple[int, ...]) -> None:
    """One bar that climbs without a break, because the picture is filling up."""
    tr.put("low", thump(ROOTS[chord]), bar, 0, 0.6)
    tr.put("pad", pad((*chord, *(n + 12 for n in chord[1:])), BAR, tone=1500), bar, 0, 0.9)
    comp(tr, bar, chord, [(0, 7), (10, 5)], 0.9)
    root = ROOTS[chord]
    walk(tr, bar, [(0, root, 6), (7, root + 7, 1), (10, root, 3), (14, 36, 2)], 0.9)
    for step in range(16):
        pitch = figure[step % len(figure)] + 12 * (step // 8)
        tr.put("arp", mallet(pitch, STEP * 1.4), bar, step, 0.26 + 0.012 * step)
        tr.put("chip", chip(pitch, STEP, 0.25), bar, step, 0.012 * step)
        tr.put("hats", hat(), bar, step, (0.2, 0.14, 0.36, 0.18)[step % 4])
    tr.kick(bar, [0, 7, 10], 0.9)
    tr.put("snare", snare(), bar, 8, 0.65)
    fill(tr, bar, [13, 14, 15], 0.45)
    tag(tr, bar + 1)


def screen(tr: Tracks, bar: float) -> None:
    scan(tr, bar, Bbmaj9, (62, 65, 69, 72, 65, 69, 72, 74))


def sprites(tr: Tracks, bar: float) -> None:
    scan(tr, bar, Gm9, (62, 67, 70, 74, 67, 70, 74, 69))


def duel(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.8)
    # Sealed cards: a low pulse and the clock.
    tr.kick(bar, [0, 6, 8, 14], 0.85)
    walk(tr, bar, [(0, 38, 2), (6, 38, 1), (8, 34, 2), (14, 33, 2)])
    comp(tr, bar, Dm11, [(0, 3)], 0.8)
    comp(tr, bar + 0.5, A7alt, [(0, 3)], 0.8)
    ticks(tr, bar, range(0, 16, 2), 0.45)
    # Cards up: the whole band.
    up = bar + 1
    groove(tr, up, busy=True)
    comp(tr, up, Dm11, [(0, 3), (3, 2), (6, 2)])
    comp(tr, up + 0.5, C9, [(0, 3), (3, 2)])
    walk(tr, up, BASSLINE[:5])
    walk(tr, up + 0.5, [(3, 40, 1), (6, 33, 2)])
    tune(tr, up, THEME[:7], sparkle=0.6)
    tr.put("low", thump(ROOTS[C9], 0.5), up, 12, 0.7)
    tag(tr, bar + 2, steps=4)
    # They swap trees, and the clock starts again.
    ticks(tr, bar + 2, range(4, 10, 2), 0.45)
    tr.kick(bar + 2, [6], 0.8)
    comp(tr, bar + 2, A7alt, [(6, 3)], 0.8)
    tr.put("bass", bass(33, 3 * STEP), bar + 2, 6, 0.5)
    groove(tr, bar + 2.625, steps=6, busy=True)
    comp(tr, bar + 2.625, Gm9, [(0, 3), (3, 2)])
    walk(tr, bar + 2.625, [(0, 31, 3), (3, 43, 1), (4, 36, 2)])
    leaves(tr, bar + 2, 10, 16)
    tag(tr, bar + 3)


def change(tr: Tracks, bar: float) -> None:
    """The band works on something, holds its breath, and lets go on beat 7."""
    tr.put("low", thump(ROOTS[Bbmaj9]), bar, 0, 0.7)
    tr.kick(bar, [0], 0.9)
    tr.put("snare", snare(), bar, 0, 0.4)
    tr.put("pad", pad(Bbmaj9, 3 * BEAT, tone=1000), bar, 0, 0.8)
    comp(tr, bar, Bbmaj9, [(0, 5), (6, 4)])
    walk(tr, bar, [(0, 34, 5), (6, 34, 2), (8, 33, 3)], 0.9)
    for step in range(12):
        tr.put("hats", shaker(), bar, step, (0.24, 0.4)[step % 2])
        if step % 8 == 4:
            tr.put("wood", wood(520), bar, step, 0.6)
    # The new name lands on beat 3, and everything climbs from there.
    up = bar + 0.75
    groove(tr, up, steps=14, busy=True, power=0.95)
    comp(tr, up, Gm9, [(0, 3), (3, 2), (6, 2)])
    comp(tr, up + 0.5, A7alt, [(0, 3), (3, 2)])
    walk(tr, up, [(0, 31, 3), (3, 43, 1), (6, 31, 2), (8, 33, 3), (11, 45, 1), (12, 33, 2)])
    for step, rise in enumerate((0, 3, 5, 8, 7, 10, 12, 15, 14, 17, 19, 22, 23, 24)):
        tr.put("arp", mallet(62 + rise, STEP * 1.4), up, step, 0.4)
    smak = bar + 1.75
    tr.kick(smak, [0], 1.1)
    tr.put("low", thump(26, 1.0), smak, 0, 1.2)
    comp(tr, smak, Dm11, [(0, 4)], 1.2)
    tr.put("bass", bass(38, 4 * STEP), smak, 0, 0.8)
    tag(tr, bar + 2)


def outro(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 1.0)
    for i in range(2):
        groove(tr, bar + i, busy=True, power=1.1)
        for half in range(2):
            chord, now = LOOP[i * 2 + half], bar + i + half / 2
            comp(tr, now, chord, [(0, 3), (3, 2), (6, 2)], 1.15)
            wide = pad((*chord, *(n + 12 for n in chord)), BAR / 2, tone=1700, attack=0.02)
            tr.put("pad", wide, now, 0, 1.0)
            for step in range(8):
                pitch = chord[(0, 2, 3, 1)[step % 4]] + 24
                tr.put("chip", chip(pitch, STEP, 0.25), now, step, 0.13 + 0.05 * (step % 3 == 0))
    walk(tr, bar, BASSLINE, 1.1)
    tune(tr, bar, THEME, gain=1.15, sparkle=1.2)
    for step, pitch, _ in THEME:
        tr.put("bell", chime(pitch - 12, 0.7), bar, step, 0.25)
    fill(tr, bar + 1, [13, 14, 15], 0.55)

    end, ring = bar + 2, 1.7 / STEP
    tr.kick(end, [0], 1.1)
    tr.put("low", thump(ROOTS[F69], 1.4), end, 0, 0.9)
    tr.put("snare", snare(), end, 0, 0.5)
    comp(tr, end, F69, [(0, ring)], 1.4)
    tr.put("bass", bass(ROOTS[F69], 1.6), end, 0, 0.7)
    tr.put("mallet", mallet(77, 1.6), end, 0, 0.8)
    for i, pitch in enumerate((69, 72, 77, 81)):
        tr.put("bell", chime(pitch, 1.6), end, i, 0.3)


GAME = 8 * BAR + 5.5 * BEAT
"""When the game's own second starts. scenes/sound.js draws its wave from the same moment."""

SCORE = Score(
    scenes={
        "intro": (intro, 2.5),
        "blind": (blind, 2.5),
        "eyes": (eyes, 3),
        "sound": (sound, 2.5),
        "screen": (screen, 1.5),
        "sprites": (sprites, 1.5),
        "duel": (duel, 3.5),
        "change": (change, 2.5),
        "outro": (outro, 3),
    },
    ride_db={0: -1, 1: -0.5, 2: 0, 2.5: 0.5, 5: 0, 7: 0.5, 8: 0, 10.5: 0.5, 13.5: 0, 19.5: 0.8, 21.5: 0.5},
    muffle=((0, 0.75, 3500, 12000), (2.5, 3.75, 900, 2200), (8, 8.875, 2600, 7000)),
    silences=(
        (2.5 * BAR - STEP, 2.5 * BAR),
        (6 * BAR + 13 * STEP, 7 * BAR),
        (GAME, 10 * BAR),
        (17 * BAR + 26 * STEP, 17 * BAR + 28 * STEP),
        (19.5 * BAR - STEP, 19.5 * BAR),
    ),
)
"""The band is off before the first title and the logo, after the hits in `eyes`, just before TURBOSMAK, and
while the game plays."""
