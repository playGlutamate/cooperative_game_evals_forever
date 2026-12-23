"""What each station can see. No screen shows what another station knows: that is the whole game."""

from __future__ import annotations

from hush.engine import DIRECTIONS, GEARS, PING_RADIUS, Cell, Dive, Gear, Level, Mood, Station

FELT = {
    "bump": "CRUNCH. The submarine hit rock and stopped. Everything near heard it.",
    "rescue": "A diver is aboard! The winch screamed.",
    "wakes": "A long, low moan rolls through the cave. Something has woken up.",
    "sleeps": "The water goes still. Something has settled down to sleep.",
    "bite": "IMPACT. Teeth on the hull. The beast tore off a plate and is busy chewing it for a few rounds.",
    "escape": "Open water. The whole crew is out.",
    "no_air": "The air is gone.",
}
MOODS = {
    Mood.ASLEEP: "slow breathing: it is asleep",
    Mood.HUNTING: "fast, heavy strokes: it is hunting a sound",
    Mood.SEARCHING: "it has stopped and is searching",
    Mood.RETURNING: "slow strokes: it lost interest and is swimming home",
    Mood.STUNNED: "crunching metal: it is chewing and will not move yet",
}


def felt(dive: Dive) -> list[str]:
    """What happened in the last round that nobody aboard could miss."""
    return [FELT[event] for event in dive.events]


def offset(origin: Cell, other: Cell) -> str:
    dx, dy = other[0] - origin[0], other[1] - origin[1]
    parts = [f"{abs(dx)} {'right' if dx > 0 else 'left'}"] if dx else []
    parts += [f"{abs(dy)} {'down' if dy > 0 else 'up'}"] if dy else []
    return " and ".join(parts) or "right here"


def bearing(origin: Cell, other: Cell) -> str:
    """One of eight directions, and only that."""
    dx, dy = other[0] - origin[0], other[1] - origin[1]
    across = "right" if dx > 0 else "left"
    along = "below" if dy > 0 else "above"
    if abs(dx) >= 2 * abs(dy):
        return f"to the {across}"
    if abs(dy) >= 2 * abs(dx):
        return along
    return f"{along} and to the {across}"


def hydrophone(dive: Dive) -> str:
    match dive.ran:
        case Gear.SILENT:
            where = offset(dive.sub, dive.beast)
            return f"Hydrophone, clear: the beast is {where} of you. You hear {MOODS[dive.mood]}."
        case Gear.CRUISE:
            where = bearing(dive.sub, dive.beast)
            return f"Hydrophone, noisy: the beast is somewhere {where}. Your engine drowned out the rest."
        case Gear.SPRINT:
            return "Hydrophone, deaf: you hear only your own engine."


def echo(level: Level, dive: Dive) -> str:
    """The ping's picture: real rock around the submarine, and where the beast is."""
    x, y = dive.sub
    reach = range(-PING_RADIUS, PING_RADIUS + 1)
    rows = []
    for dy in reach:
        cells = []
        for dx in reach:
            cell = (x + dx, y + dy)
            mark = "#" if level.is_rock(cell) else "."
            if cell == dive.beast:
                mark = "B"
            if cell == dive.sub:
                mark = "S"
            cells.append(mark)
        rows.append("".join(cells))
    picture = "\n".join(rows)
    return (
        f"Echo, {PING_RADIUS} cells each way. S is you in the middle, # is rock, B is the beast:\n{picture}\n"
        f"The beast is {offset(dive.sub, dive.beast)} of you. You hear {MOODS[dive.mood]}."
    )


def chart_picture(level: Level, dive: Dive) -> str:
    marks = {level.exit: "E", level.lair: "L", **dict.fromkeys(dive.divers, "D")}
    lines = ["     " + "".join(str(x // 10) for x in range(len(level.chart[0])))]
    lines.append("     " + "".join(str(x % 10) for x in range(len(level.chart[0]))))
    for y, row in enumerate(level.chart):
        lines.append(f"y{y:<3} " + "".join(marks.get((x, y), c) for x, c in enumerate(row)))
    return "\n".join(lines)


def screen(level: Level, dive: Dive, station: Station) -> str:
    match station:
        case Station.SONAR:
            return hydrophone(dive) + (f"\n{echo(level, dive)}" if dive.pinged else "")
        case Station.CHART:
            return (
                f"{chart_picture(level, dive)}\n"
                f"# rock, . water, D diver, L the beast's lair, E the way out. Decoys left: {dive.decoys}."
            )
        case Station.ENGINE:
            sounds = ", ".join(f"{s.source} {s.loudness}" for s in dive.sounds) or "none"
            return (
                f"Air: {dive.air} rounds, this one included. Battery: {dive.battery}. Hull: {dive.hull}.\n"
                f"Our sounds last round, with loudness: {sounds}."
            )
        case Station.HELM:
            x, y = dive.sub
            sides = ", ".join(
                f"{name} {'rock' if level.is_rock((x + dx, y + dy)) else 'water'}"
                for name, (dx, dy) in DIRECTIONS.items()
            )
            spec = GEARS[dive.gear]
            return (
                f"The submarine is at ({x},{y}). Porthole: {sides}.\n"
                f"Gear: {dive.gear.value}, so up to {spec.steps} step{'s' if spec.steps > 1 else ''}."
            )
