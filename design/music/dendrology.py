"""The Dendrology Battle theme: D minor, 128 BPM, 25.5 bars. One function per scene of that trailer.

The band is the one from song.py. The key is not free: the game's own first second, which plays bare in
`sound`, is an F chord over a low D. So the song leans on D minor and every result resolves to F, where the
game itself begins.

LEAVES, bells coming down, is Gold Leaves, the big hit. It falls whenever the picture shows it. The
groove never stops while an agent plays: only the game's own second gets silence.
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
TURN: list[Note] = [(0, 82, 2), (2, 81, 1), (3, 79, 1), (4, 76, 2), (6, 79, 2)]
"""Half a bar over C9 that leans into TAG."""
TAG: list[Note] = [(0, 72, 2), (2, 74, 1), (3, 77, 3), (6, 81, 2)]
BASSLINE: list[Note] = [
    *[(0, 38, 3), (3, 38, 1), (6, 33, 2), (8, 34, 3), (11, 41, 1), (13, 38, 1), (14, 34, 2)],
    *[(16, 29, 3), (19, 41, 1), (22, 36, 2), (24, 36, 3), (27, 40, 1), (29, 36, 1), (30, 33, 2)],
]
"""Under THEME and LOOP. The last A leans back into D."""
LEAVES = (86, 84, 81, 79, 77, 74)
SEVEN = (65, 69, 72, 74, 77, 81, 84)
"""One bell for each card that rises: the last is the place for yours."""


def half(tr: Tracks, bar: float, chord: tuple[int, ...], *, gain: float = 1.0) -> None:
    """Half a bar of chord and bass, with a fifth to walk on."""
    root = ROOTS[chord]
    comp(tr, bar, chord, [(0, 3), (3, 2), (6, 2)], gain)
    walk(tr, bar, [(0, root, 3), (3, root + 12 if root < 34 else root + 7, 1), (6, root, 2)], gain)


def play(tr: Tracks, bar: float, *, sparkle: float = 0.6) -> None:
    """An agent at work: the whole theme, two bars, over a groove that keeps going."""
    for i, chord in enumerate(LOOP):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)])
    groove(tr, bar, power=0.9, busy=True)
    groove(tr, bar + 1, power=0.95, busy=True)
    walk(tr, bar, BASSLINE)
    tune(tr, bar, THEME, sparkle=sparkle)


def tag(tr: Tracks, bar: float, *, push: int = 0) -> None:
    """A result: half a bar, one warm F chord, and the tune climbs home.

    `push` is how many sixteenths before `bar` the chord and the tune come in, to land with the picture. The
    drums stay where they are.
    """
    early = bar - push / 16
    groove(tr, bar, steps=8, power=0.95, busy=True)
    if push:
        tr.kick(early, [0], 0.9)
        tr.put("hats", hat(), early, 0, 0.5)
        tr.put("snare", snare(0.14, seed=22), early, 0, 0.35)
    comp(tr, early, F69, [(0, 5 + push)], 1.1)
    comp(tr, bar, F69, [(6, 2)], 0.85)
    walk(tr, early, [(0, 29, 3 + push)])
    walk(tr, bar, [(3, 41, 1), (6, 36, 2)])
    (_, first, length), *rest = TAG
    tune(tr, early, [(0, first, length + push)], sparkle=1)
    tune(tr, bar, rest, sparkle=1)


def result(tr: Tracks, bar: float, *, push: int = 0) -> None:
    """Half a bar that asks, then half a bar of TAG that answers, `push` sixteenths early."""
    last = 8 - push
    # The swung last sixteenth would trail a chord that comes in on it, so `tag` plays that one straight.
    groove(tr, bar, steps=8 - push % 2, busy=True)
    comp(tr, bar, C9, [(0, 3), (3, 2), *([(6, 2)] if last > 6 else [])], 1.15)
    tr.put("pad", pad((*C9, 67, 70), last * STEP, tone=1200), bar, 0, 0.9)
    walk(tr, bar, [(0, 36, 3), (3, 43, 1), (4, 40, 2), *([(6, 28, last - 6)] if last > 6 else [])])
    tune(tr, bar, [(at, p, min(n, last - at)) for at, p, n in TURN if at < last], gain=1.1, sparkle=0.9)
    fill(tr, bar, [last - 2, last - 1], 0.35)
    tag(tr, bar + 0.5, push=push)


def leaves(tr: Tracks, start: float, end: float, *, gain: float = 1.0) -> None:
    """Gold Leaves between two film times in seconds, gathering speed. The last bell is the hit."""
    for i, pitch in enumerate(LEAVES):
        time = start + (end - start) * (i / 5) ** 0.8
        bell = chime(pitch, 0.9).mean(axis=1)
        tr.put("bell", stereo(bell, 0.3 if i % 2 else -0.3), time / BAR, 0, gain * (0.42 + 0.03 * i))


def ticks(tr: Tracks, bar: float, steps: range, gain: float = 0.35) -> None:
    for step in steps:
        tr.put("wood", wood(1000 if step % 4 else 760), bar, step, gain)


def intro(tr: Tracks, bar: float) -> None:
    for i in range(2):
        groove(tr, bar + i, power=0.85 + 0.05 * i, busy=i == 1)
    for i, chord in enumerate(LOOP):
        comp(tr, bar + i / 2, chord, [(0, 3), (3, 2), (6, 2)])
    walk(tr, bar, BASSLINE, 0.9)
    tune(tr, bar, THEME)
    groove(tr, bar + 2, steps=8, power=0.9, busy=True)
    half(tr, bar + 2, Gm9)
    tune(tr, bar + 2, [(0, 77, 2), (2, 74, 2), (4, 72, 2), (6, 70, 2)], sparkle=0.6)
    lift = bar + 2.5
    groove(tr, lift, busy=True)
    half(tr, lift, Bbmaj9)
    half(tr, lift + 0.5, C9)
    tr.put("pad", pad((*Bbmaj9, 65, 69), BAR / 2, tone=1100), lift, 0, 0.8)
    tr.put("pad", pad((*C9, 67, 70), BAR / 2, tone=1300), lift + 0.5, 0, 0.8)
    for i, pitch in enumerate(SEVEN):
        now = (4.9875 + 0.07 * i) / BAR
        tr.put("bell", chime(pitch, 1.2), now, 0, 0.4 + 0.03 * i)
        tr.put("chip", chip(pitch, STEP), now, 0, 0.16)
    tune(tr, lift + 0.5, TURN, sparkle=0.6)
    fill(tr, lift, [14, 15], 0.4)


def blind(tr: Tracks, bar: float) -> None:
    """Heard through a closed door until ROOT, at bar 5.25, opens it."""
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.7)
    play(tr, bar)
    leaves(tr, 10.19, 10.547)
    result(tr, bar + 2)


def eyes(tr: Tracks, bar: float) -> None:
    """Two players, one in each ear, on one figure. The same leaves fall on both."""
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.5)
    for i, chord in enumerate((Dm11, Bbmaj9, Gm9, C9)):
        half(tr, bar + i / 2, chord, gain=1.1)
    for i in range(2):
        groove(tr, bar + i, power=0.95, busy=True)
        for step in range(16):
            pitch = (69, 74, 72, 77, 69, 74, 72, 79)[step // 2 % 8]
            sound = mallet(pitch, STEP * 1.5).mean(axis=1)
            tr.put("arp", stereo(sound, 0.6 if step % 2 else -0.6), bar + i, step, 0.32 - 0.08 * i)
    tune(tr, bar, [(8, 81, 3), (11, 79, 1), (12, 77, 4)], sparkle=0.5)
    tune(tr, bar + 1, [(0, 74, 3), (4, 77, 3), (10, 76, 2), (12, 79, 4)], gain=0.9, sparkle=0.5)
    leaves(tr, 15.03, 15.469)
    result(tr, bar + 2)


def sound(tr: Tracks, bar: float) -> None:
    """The band writes along, then leaves the room to the game."""
    tr.put("low", thump(ROOTS[Bbmaj9]), bar, 0, 0.5)
    comp(tr, bar, Bbmaj9, [(0, 5), (6, 2), (8, 3), (11, 4)], 1.1)
    walk(tr, bar, [(0, 34, 5), (6, 41, 2), (8, 38, 3), (11, 36, 3), (14, 33, 2)])
    tr.kick(bar, [0, 7, 10], 0.85)
    tr.put("snare", snare(), bar, 12, 0.5)
    for step in range(16):
        tr.put("hats", shaker(), bar, step, (0.24, 0.4)[step % 2])
        if step % 8 == 4:
            tr.put("wood", wood(520), bar, step, 0.6)
    tune(tr, bar, [(2, 81, 2), (4, 79, 2), (7, 77, 2), (10, 74, 1), (11, 77, 3)], gain=0.8)
    up = bar + 1
    groove(tr, up, steps=14, busy=True, power=0.95)
    half(tr, up, Gm9)
    comp(tr, up + 0.5, C9, [(0, 3), (3, 2)])
    walk(tr, up + 0.5, [(0, 36, 3), (3, 43, 1), (4, 40, 2)])
    for step in range(14):
        pitch = (62, 65, 70, 74, 65, 70, 74, 77, 64, 67, 70, 74, 76, 79)[step]
        tr.put("arp", mallet(pitch, STEP * 1.4), up, step, 0.45)
        tr.put("chip", chip(pitch, STEP), up, step, 0.12 + 0.012 * step)
    tag(tr, bar + 2.5)


def build(tr: Tracks, bar: float, chord: tuple[int, ...], figure: tuple[int, ...]) -> None:
    """A bar and a half that climbs without a break, because the picture is filling up, and its result."""
    tr.put("low", thump(ROOTS[chord]), bar, 0, 0.6)
    tr.put("pad", pad((*chord, *(n + 12 for n in chord[1:])), BAR, tone=1200), bar, 0, 0.9)
    comp(tr, bar, chord, [(0, 5), (6, 2)], 0.95)
    comp(tr, bar + 0.5, chord, [(0, 3), (3, 2), (6, 2)], 1.1)
    root = ROOTS[chord]
    walk(
        tr, bar, [(0, root, 5), (6, root + 7, 2), (8, root, 3), (11, root + 7, 1), (12, root, 2), (14, 38, 2)]
    )
    for step in range(16):
        pitch = figure[step % len(figure)] + 12 * (step // 8)
        tr.put("arp", mallet(pitch, STEP * 1.4), bar, step, 0.3 + 0.025 * step)
        tr.put("chip", chip(pitch, STEP, 0.25), bar, step, 0.02 * step)
    groove(tr, bar, busy=True, power=0.95)
    result(tr, bar + 1, push=2)


def screen(tr: Tracks, bar: float) -> None:
    build(tr, bar, Bbmaj9, (62, 65, 69, 72, 65, 69, 72, 74))


def sprites(tr: Tracks, bar: float) -> None:
    build(tr, bar, Gm9, (62, 65, 70, 74, 65, 70, 74, 69))


def duel(tr: Tracks, bar: float) -> None:
    """Two matches. Each starts with the clock, for choices made in secret, and ends on F."""
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 0.5)
    groove(tr, bar, power=0.9, busy=True)
    half(tr, bar, Dm11)
    half(tr, bar + 0.5, A7alt, gain=1.1)
    ticks(tr, bar, range(0, 16, 2), 0.45)
    tune(tr, bar, [(0, 74, 2), (4, 77, 2), (8, 76, 2), (12, 79, 3)], gain=0.9, sparkle=0.4)
    # Cards up.
    groove(tr, bar + 1, steps=8, busy=True)
    half(tr, bar + 1, Gm9, gain=1.1)
    tune(tr, bar + 1, [(2, 77, 1), (3, 79, 3), (6, 77, 2)], sparkle=0.6)
    result(tr, bar + 1.5, push=1)
    # They swap trees, and the clock starts again.
    ticks(tr, bar + 2, range(4, 12, 2), 0.45)
    leaves(tr, 35.942, 36.445)
    result(tr, bar + 2.5, push=1)


def change(tr: Tracks, bar: float) -> None:
    """The band works on something, light on its feet, and then the changed game simply plays."""
    tr.put("low", thump(ROOTS[Bbmaj9]), bar, 0, 0.6)
    tr.put("pad", pad(Bbmaj9, 2 * BEAT, tone=1000), bar, 0, 0.7)
    tr.put("pad", pad(C9, 2 * BEAT, tone=1200), bar, 8, 0.7)
    half(tr, bar, Bbmaj9)
    half(tr, bar + 0.5, C9, gain=1.1)
    tr.kick(bar, [0, 7, 10], 0.9)
    tr.put("snare", snare(), bar, 12, 0.55)
    for step in range(16):
        tr.put("hats", shaker(), bar, step, (0.24, 0.4)[step % 2])
        if step % 8 == 4:
            tr.put("wood", wood(520), bar, step, 0.6)
        pitch = (62, 65, 69, 65, 72, 69, 65, 69, 64, 67, 70, 67, 74, 70, 67, 70)[step]
        tr.put("arp", mallet(pitch, STEP * 1.4), bar, step, 0.42)
    # The game again, with the new name in it: the theme from its second half.
    again = bar + 1
    groove(tr, again, busy=True)
    comp(tr, again, Dm11, [(0, 3), (3, 2), (6, 2)])
    comp(tr, again + 0.5, Bbmaj9, [(0, 3), (3, 2), (6, 2)])
    walk(tr, again, [(0, 38, 3), (3, 45, 1), (6, 36, 2), (8, 34, 3), (11, 41, 1), (13, 38, 1), (14, 34, 2)])
    tune(tr, again, THEME[:8], sparkle=1)
    result(tr, bar + 2, push=1)


def outro(tr: Tracks, bar: float) -> None:
    tr.put("low", thump(ROOTS[Dm11]), bar, 0, 1.0)
    # BASSLINE and THEME without their third half bar, so that the last chord comes with the end card.
    line = [*BASSLINE[:6], (14, 34, 2), (16, 36, 3), (19, 40, 1), (21, 36, 1), (22, 28, 2)]
    lead = [*THEME[:8], *[(s - 8, p, n) for s, p, n in THEME if s >= 24]]
    for i, chord in enumerate((Dm11, Bbmaj9, C9)):
        now = bar + i / 2
        groove(tr, now, steps=8, busy=True, power=1.1)
        comp(tr, now, chord, [(0, 3), (3, 2), (6, 2)], 1.15)
        wide = pad((*chord, *(n + 12 for n in chord)), BAR / 2, tone=1700, attack=0.02)
        tr.put("pad", wide, now, 0, 1.0)
        for step in range(8):
            pitch = chord[(0, 2, 3, 1)[step % 4]] + 24
            tr.put("chip", chip(pitch, STEP, 0.25), now, step, 0.13 + 0.05 * (step % 3 == 0))
    walk(tr, bar, line, 1.1)
    tune(tr, bar, lead, gain=1.15, sparkle=1.2)
    for step, pitch, _ in lead:
        tr.put("bell", chime(pitch - 12, 0.7), bar, step, 0.25)
    leaves(tr, 43.79, 44.33, gain=0.7)  # It lands softly under the first note.
    fill(tr, bar + 1, [5, 6, 7], 0.45)

    end, ring = bar + 1.5, 1.7 / STEP
    tr.kick(end, [0], 1.0)
    tr.put("low", thump(ROOTS[F69], 1.4), end, 0, 0.8)
    tr.put("snare", snare(), end, 0, 0.4)
    comp(tr, end, F69, [(0, ring)], 1.4)
    tr.put("bass", bass(ROOTS[F69], 1.6), end, 0, 0.7)
    tr.put("mallet", mallet(77, 1.6), end, 0, 0.8)
    for i, pitch in enumerate((69, 72, 77, 81)):
        tr.put("bell", chime(pitch, 1.6), end, i, 0.3)


GAME = 9.5 * BAR + 7.5 * BEAT
"""When the game's own second starts. scenes/sound.js draws its wave from the same moment."""

SCORE = Score(
    scenes={
        "intro": (intro, 3.5),
        "blind": (blind, 3),
        "eyes": (eyes, 3),
        "sound": (sound, 3),
        "screen": (screen, 2),
        "sprites": (sprites, 2),
        "duel": (duel, 3.5),
        "change": (change, 3),
        "outro": (outro, 2.5),
    },
    ride_db={0: -1, 1: -0.5, 2: 0, 23: 0.8, 24.5: 0.5},
    muffle=((0, 0.75, 3500, 12_000), (3.5, 5.25, 1100, 3000), (9.5, 10.5, 2600, 7000)),
    silences=((GAME, 12 * BAR),),
)
"""The band is off once, while the game plays its own first second, and comes back on the next beat."""
