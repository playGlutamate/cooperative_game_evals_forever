"""All playtests of a plan on one page: which are ready, what was played when, and what was found how often.

It reads what `schedule` kept in the plan's `history`, and nothing else. It plays nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from html import escape
from itertools import pairwise
from pathlib import Path
from statistics import fmean
from typing import TYPE_CHECKING

from playtester.gates import Readiness, ready
from playtester.history import Kept, read
from playtester.report.compare import same_finding

if TYPE_CHECKING:
    from playtester.scheduler import Playtest

LONGEST_WORDS = 300  # of a finding, on the page


@dataclass(frozen=True, slots=True)
class Finding:
    """One finding over all runs of a playtest."""

    id: str
    """Stays the same while the first run that had it is kept."""
    kind: str
    basis: str
    title: str
    detail: str
    first: str
    """When it was first seen, UTC."""
    last: str
    seen: int
    """In how many runs."""
    since: int
    """How many whole runs came after the last that had it. 0: the newest one has it."""


@dataclass(frozen=True, slots=True)
class Standing:
    """One playtest, as it stands."""

    readiness: Readiness
    history: tuple[Kept, ...]
    """All that was kept, the oldest first, also what does not count for the gates."""
    findings: tuple[Finding, ...]
    """Those of the newest run first."""

    @property
    def name(self) -> str:
        return self.readiness.name

    @property
    def state(self) -> str:
        if self.readiness.ready:
            return "ready"
        return "not ready" if self.history else "never played"


def findings_of(history: Sequence[Kept]) -> tuple[Finding, ...]:
    """What was found, each once, however many runs had it. Two are the same as in `report OLD NEW`."""
    groups: list[list[tuple[int, dict[str, str]]]] = []
    for number, one in enumerate(history):
        for found in map(dict, one.findings):
            group = next((g for g in groups if same_finding(g[-1][1], found)), None)
            if group is None:
                groups.append(group := [])
            group.append((number, found))
    out = []
    for group in groups:
        (first, words), (last, newest) = group[0], group[-1]
        key = "\n".join((history[first].name, history[first].run, words["kind"], words["title"]))
        out.append(
            Finding(
                id=hashlib.sha256(key.encode()).hexdigest()[:8],
                kind=newest["kind"],
                basis=newest["basis"],
                title=newest["title"],
                detail=newest["detail"],
                first=history[first].began,
                last=history[last].began,
                seen=len({number for number, _ in group}),
                since=sum(one.whole for one in history[last + 1 :]),
            )
        )
    return tuple(sorted(out, key=lambda one: (one.since, one.basis != "measured", -one.seen)))


def status(playtests: Iterable[Playtest], history: str | Path, *, folder: str | Path = ".") -> list[Standing]:
    out = []
    for one in ready(playtests, history, folder=folder):
        kept = tuple(read(Path(folder) / history, one.name))
        out.append(Standing(one, kept, findings_of(kept)))
    return out


STYLE = """
:root { color-scheme: light dark; --page: #f6f5f1; --card: #fff; --ink: #1d1c1a; --soft: #66625a;
  --line: #dcd8ce; --bad: #b3261e; --good: #1c6b3a; }
@media (prefers-color-scheme: dark) { :root { --page: #161614; --card: #211f1d; --ink: #edeae3;
  --soft: #a8a297; --line: #3a3733; --bad: #ff9a90; --good: #7fd19c; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--page); color: var(--ink); font: 16px/1.5 system-ui, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { font-size: 1.8rem; line-height: 1.25; margin: 0 0 4px; } h2 { font-size: 1.2rem; margin: 0; }
h3 { font-size: 1rem; margin: 16px 0 4px; } p { margin: 4px 0; overflow-wrap: anywhere; }
a { color: inherit; } .soft { color: var(--soft); } .good { color: var(--good); } .bad { color: var(--bad); }
section { background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px;
  margin: 14px 0; }
.wide { overflow-x: auto; } table { border-collapse: collapse; width: 100%; font-size: .92rem; }
th, td { text-align: left; vertical-align: top; padding: 5px 12px 5px 0;
  border-bottom: 1px solid var(--line); }
th { color: var(--soft); font-weight: 600; } td.n { font-variant-numeric: tabular-nums; }
tr.other td { border-top: 2px solid var(--ink); } ul { margin: 4px 0; padding-left: 20px; }
"""


def _when(began: str) -> str:
    return escape(began[:16].replace("T", " "))


def _number(value: float | None) -> str:
    return "–" if value is None else f"{round(value, 2):g}"


def _table(head: Sequence[str], rows: Iterable[str]) -> str:
    cells = "".join(f'<th scope="col">{escape(one)}</th>' for one in head)
    body = f"<thead><tr>{cells}</tr></thead><tbody>{''.join(rows)}</tbody>"
    return f'<div class="wide"><table>{body}</table></div>'


def _measured_by(one: Kept) -> tuple[object, ...]:
    """Numbers of two runs can be compared only if this is the same."""
    return one.agents, one.answered_by, one.judge, tuple(sorted(one.scores))


def _who(one: Kept) -> str:
    """Who was asked to play, and who answered if that was somebody else."""
    asked = " + ".join(one.agents)
    other = [model for model in one.answered_by if not any(agent.endswith(model) for agent in one.agents)]
    return f"{asked} (answered by {', '.join(other)})" if other else asked


def _history(kept: Sequence[Kept]) -> str:
    names = list(dict.fromkeys(name for one in kept for name in ("enjoyment", "confusion", *one.scores)))
    rows = []
    for number in reversed(range(len(kept))):
        one = kept[number]
        after = kept[number + 1] if number + 1 < len(kept) else one
        result = one.status if one.whole else f"{one.status}, broken off"
        cells = [
            _when(one.began), escape(result), escape(_who(one)), escape(one.judge or "–"),
            *(_number(one.number(name)) for name in names), "–" if one.cost is None else f"${one.cost:.2f}",
            escape(one.container or "–"), escape(one.commit or "–"),
            escape(", ".join(f"{key} {value}" for key, value in one.labels.items()) or "–"),
        ]  # fmt: skip
        other = ' class="other"' if _measured_by(one) != _measured_by(after) else ""
        rows.append(f"<tr{other}>{''.join(f'<td class=n>{cell}</td>' for cell in cells)}</tr>")
    titles = [name.replace("_", " ") for name in names]
    head = ["Played, UTC", "Result", "Players", "Judge", *titles, "Cost", "Container", "Commit", "Labels"]
    note = ""
    if any(_measured_by(a) != _measured_by(b) for a, b in pairwise(kept)):
        note = (
            "<p class=soft>A thick line: other players, another judge or other criteria. Do not compare the "
            "numbers above it with those below.</p>"
        )
    return f"<h3>History</h3>{_table(head, rows)}{note}"


def _findings(findings: Sequence[Finding]) -> str:
    rows = []
    for one in findings:
        now = "in the newest run" if not one.since else f"not in the last {one.since}"
        words = one.detail if len(one.detail) <= LONGEST_WORDS else f"{one.detail[:LONGEST_WORDS]}…"
        cells = (
            f"<strong>{escape(one.title)}</strong><br><span class=soft>{escape(words)}</span>",
            f"{escape(one.kind.replace('_', ' '))}, {escape(one.basis)}",
            f"{one.seen} run{'s' * (one.seen != 1)}, {now}",
            _when(one.first), _when(one.last), f"<code>{one.id}</code>",
        )  # fmt: skip
        rows.append(f"<tr>{''.join(f'<td>{cell}</td>' for cell in cells)}</tr>")
    return "<h3>Findings</h3>" + _table(["What", "Kind", "Seen", "First, UTC", "Last, UTC", "Id"], rows)


def _section(one: Standing) -> str:
    colour = "good" if one.readiness.ready else "bad"
    parts = [f'<h2>{escape(one.name)} <span class="{colour}">{one.state}</span></h2>']
    if one.readiness.missing:
        parts.append(f"<ul>{''.join(f'<li>{escape(why)}</li>' for why in one.readiness.missing)}</ul>")
    if one.history:
        parts.append(_history(one.history))
    if one.findings:
        parts.append(_findings(one.findings))
    return f'<section id="{escape(one.name)}">{"".join(parts)}</section>'


def page(standings: Sequence[Standing], made: str) -> str:
    """One HTML file without scripts, that needs nothing else. `made` says when, in UTC."""
    count = sum(one.readiness.ready for one in standings)
    runs = [kept for one in standings for kept in one.history]
    unknown = sum(one.cost is None for one in runs)
    spent = f"${sum(one.cost or 0 for one in runs):.2f} spent" + (f", {unknown} not known" if unknown else "")
    rows = []
    for one in standings:
        newest = one.history[-1] if one.history else None
        felt = [k.numbers["enjoyment"] for k in one.readiness.plays if k.numbers.get("enjoyment") is not None]
        cells = (
            f'<a href="#{escape(one.name)}">{escape(one.name)}</a>',
            f'<span class="{"good" if one.readiness.ready else "bad"}">{one.state}</span>',
            _when(newest.began) if newest else "–",
            escape(newest.status) if newest else "–",
            _number(fmean(value for value in felt if value is not None)) if felt else "–",
            escape(newest.container or "–") if newest else "–",
            str(len(one.history)),
        )
        rows.append(f"<tr>{''.join(f'<td>{cell}</td>' for cell in cells)}</tr>")
    head = ("Playtest", "State", "Last played, UTC", "Result", "Enjoyment", "Container", "Runs")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Status of the playtests</title>
<style>{STYLE}</style>
</head>
<body><main>
<h1>{count} of {len(standings)} ready</h1>
<p class="soft">{len(runs)} runs, {spent}. Made {_when(made)} UTC.</p>
<section>{_table(head, rows)}</section>
{"".join(map(_section, standings))}
<p class="soft">What a model says about itself is not a measure of fun.
For questions, reach out to PlayGlutamate.</p>
</main></body>
</html>
"""
