"""Draws the posted results as one SVG: who passed each task, and how long it took."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from html import escape
from statistics import median

from core.errors import UsageError
from core.models import seat
from core.rollouts import Catalog
from core.tasks import Task
from interfaces import PlayerModel, RolloutRecord

INK, QUIET, GRID, AXIS, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
SERIES = ("#257de0", "#f47230", "#00b894")  # one per model, in the order the caller names them
GOOD, BAD = "#0aac23", "#dc3c3d"
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"

LEFT, NAMES, MARK, PLOT, RIGHT = 24, 250, 78, 400, 70
TOP, BAR, GAP, PAD, HEADING = 104, 11, 2, 12, 34


@dataclass(frozen=True, slots=True)
class Cell:
    """One model on one task. `minutes` is the median of its attempts, or None for matches."""

    good: int
    total: int
    minutes: float | None


def draw(catalog: Catalog, names: Sequence[str]) -> str:
    """`names` are written as for `run`, so `openai:x` and `claude:x` are different columns."""
    if not 1 <= len(names) <= len(SERIES):
        raise UsageError(f"name 1 to {len(SERIES)} models")
    models = [seat(name) for name in names]
    cells = {(t.id, m): _cell(catalog, t, m) for t in catalog.tasks for m in models}
    tried = [t for t in catalog.tasks if any(cells[t.id, m].total for m in models)]
    groups = [
        (environment.title, tasks)
        for environment in catalog.environments
        if (tasks := [t for t in tried if t.environment_dir == environment.path])
    ]
    longest = max((c.minutes or 0 for c in cells.values()), default=0)
    step = next((s for s in (1, 2, 5, 10, 20, 30, 60) if longest <= 5 * s), 120)
    ticks = range(0, (int(longest // step) + 2) * step, step)
    row = len(models) * (BAR + GAP) + PAD
    plot_x = LEFT + NAMES + MARK * len(models) + 16
    height = TOP + sum(HEADING + row * len(tasks) for _, tasks in groups)
    width = plot_x + PLOT + RIGHT

    def x(minutes: float) -> float:
        return plot_x + PLOT * minutes / ticks[-1]

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height + 44}" font-family="{FONT}"'
        ' role="img" aria-label="Results of every task by model, with the time each attempt took">',
        f'<rect width="100%" height="100%" fill="{SURFACE}"/>',
        _text(LEFT, 34, "Results so far", size=20, weight=600),
        _text(LEFT, 56, f"{_subtitle(cells.values())} {_efforts(catalog, models)}".strip(), fill=QUIET),
        _text(plot_x, 88, "Minutes per attempt", fill=QUIET),
    ]
    for i, model in enumerate(models):
        middle = LEFT + NAMES + MARK * i + MARK / 2
        out.append(f'<rect x="{middle - 34}" y="78" width="10" height="10" rx="2" fill="{SERIES[i]}"/>')
        out.append(_text(middle - 20, 88, _short(model.model)))
    for tick in ticks:
        colour = GRID if tick else AXIS
        out.append(f'<path d="M{x(tick):.1f} {TOP}V{height}" stroke="{colour}"/>')
        out.append(_text(x(tick), height + 20, str(tick), fill=QUIET, anchor="middle"))

    y = float(TOP)
    for title, tasks in groups:
        out.append(_text(LEFT, y + 23, title, weight=600))
        y += HEADING
        for task in tasks:
            out.append(_text(LEFT, y + row / 2 + 4, task.path.name))
            for i, model in enumerate(models):
                cell = cells[task.id, model]
                out.append(_mark(LEFT + NAMES + MARK * i + MARK / 2, y + row / 2, cell, task.competitive))
                if cell.minutes is not None:
                    top = y + PAD / 2 + i * (BAR + GAP)
                    out.append(_bar(plot_x, top, x(cell.minutes) - plot_x, SERIES[i]))
                    out.append(_text(x(cell.minutes) + 6, top + 9.5, f"{cell.minutes:.1f}", size=11))
            y += row
    if len(tried) < len(catalog.tasks):
        # Without a number, which every new task would make wrong.
        words = f"Tasks that {_these(models)} not attempted are left out."
        out.append(_text(LEFT, height + 20, words, fill=QUIET))
    return "\n".join([*out, "</svg>", ""])


def _same(player: PlayerModel, model: PlayerModel) -> bool:
    return (player.model, player.harness) == (model.model, model.harness)


def _cell(catalog: Catalog, task: Task, model: PlayerModel) -> Cell:
    records = [r.record for r in catalog.rollouts if r.current and r.record.task == task.id]
    if task.competitive:
        seats = [(r, i) for r in records for i, p in enumerate(r.players) if _same(p, model)]
        return Cell(sum(r.verdict.winner == i for r, i in seats), len(seats), None)
    mine: list[RolloutRecord] = [r for r in records if (r.model, r.harness) == (model.model, model.harness)]
    minutes = median(r.duration_sec for r in mine) / 60 if mine else None
    return Cell(sum(r.verdict.passed for r in mine), len(mine), minutes)


def _these(models: Sequence[PlayerModel]) -> str:
    return "this model has" if len(models) == 1 else "these models have"


def _subtitle(cells: Iterable[Cell]) -> str:
    most = max((c.total for c in cells if c.minutes is not None), default=0)
    return (
        "One attempt per model per task, apart from matches."
        if most <= 1
        else "Passes of all attempts, and their median time."
    )


def _efforts(catalog: Catalog, models: Sequence[PlayerModel]) -> str:
    """The setting each model ran at. Without it, the chart invites an unfair comparison."""
    found: list[str] = []
    for model in models:
        efforts: set[str] = set()
        for record in (r.record for r in catalog.rollouts if r.current):
            efforts |= {p.effort for p in record.players if _same(p, model)}
            if not record.players and (record.model, record.harness) == (model.model, model.harness):
                efforts.add(record.effort)
        if efforts:
            found.append(f"{_short(model.model)} {' and '.join(sorted(efforts))}")
    return f"Effort: {', '.join(found)}." if found else ""


def _short(model: str) -> str:
    """claude-opus-5-6 becomes Opus 5.6."""
    family, *version = model.removeprefix("claude-").split("-")
    return f"{family.capitalize()} {'.'.join(version)}".strip()


def _mark(x: float, y: float, cell: Cell, competitive: bool) -> str:  # noqa: FBT001
    if not cell.total:
        return _text(x, y + 4, "–", fill=QUIET, anchor="middle")
    if competitive:
        return _text(x, y + 4, f"won {cell.good} of {cell.total}", anchor="middle")
    if cell.total > 1:
        return _text(x, y + 4, f"{cell.good} of {cell.total}", anchor="middle")
    path, colour = ("M-4 0l3 3l5 -6", GOOD) if cell.good else ("M-3.5 -3.5l7 7M3.5 -3.5l-7 7", BAD)
    word = "pass" if cell.good else "fail"
    return (
        f'<g transform="translate({x - 16} {y})"><circle r="8" fill="{colour}"/>'
        f'<path d="{path}" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round"/></g>'
        + _text(x - 3, y + 4, word)
    )


def _bar(x: float, y: float, width: float, colour: str) -> str:
    r = min(4.0, width)
    d = f"M{x} {y}h{width - r:.1f}q{r} 0 {r} {r}v{BAR - 2 * r}q0 {r} -{r} {r}h-{width - r:.1f}z"
    return f'<path d="{d}" fill="{colour}"/>'


def _text(
    x: float,
    y: float,
    words: str,
    *,
    size: int = 13,
    fill: str = INK,
    weight: int = 400,
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}"'
        f' text-anchor="{anchor}">{escape(words)}</text>'
    )
