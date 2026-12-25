"""How much viewers agree. Counting only: no model is asked here."""

from __future__ import annotations

import itertools
import statistics
from collections import Counter
from collections.abc import Sequence
from typing import Any

from playtester.agents.interface import JsonObject
from playtester.films.views import BAD, View

BUNCHED = 0.1  # standard deviation of all scores, under which they tell films apart badly. A choice of ours
TOGETHER = 1.0  # seconds: marks this close are about the same moment


def share(part: float, whole: float) -> float | None:
    return round(part / whole, 2) if whole else None


def gap(numbers: Sequence[float]) -> float | None:
    """How far two of them are apart, on average over all pairs."""
    pairs = [abs(a - b) for a, b in itertools.combinations(numbers, 2)]
    return round(statistics.fmean(pairs), 2) if pairs else None


def pairs_alike(answers: Sequence[str]) -> float | None:
    """Of all pairs of viewers, the share that gave the same answer."""
    pairs = list(itertools.combinations(answers, 2))
    return share(sum(a == b for a, b in pairs), len(pairs))


def shared_moments(views: Sequence[View]) -> list[JsonObject]:
    """Moments that at least two viewers marked, the ones that most of them marked first."""
    marks = sorted(((m.at, view.viewer, m) for view in views for m in view.marks), key=lambda one: one[0])
    found = []
    while marks:
        start = marks[0][0]
        near = [one for one in marks if one[0] - start < TOGETHER]
        marks = marks[len(near) :]
        if len(viewers := sorted({viewer for _, viewer, _ in near})) < 2:
            continue
        felt = Counter(m.feeling for _, _, m in near)
        tones = {m.feeling in BAD for _, _, m in near}
        found.append(
            {
                "from": start,
                "to": near[-1][0],
                "viewers": viewers,
                "feelings": dict(felt.most_common()),
                "agreed": len(tones) == 1,
            }
        )
    return sorted(found, key=lambda one: (-len(one["viewers"]), one["from"]))


def of_views(views: Sequence[View], names: Sequence[str]) -> JsonObject:
    swipes = sorted(view.swiped_at for view in views if view.swiped_at is not None)
    scores: dict[str, Any] = {}
    every: list[float] = []
    for name in names:
        given = [
            s.score for view in views for s in view.scores if s.criterion == name and s.score is not None
        ]
        every += given
        scores[name] = {
            "mean": round(statistics.fmean(given), 2) if given else None,
            "lowest": min(given, default=None),
            "highest": max(given, default=None),
            "gap": gap(given),
            "given_by": len(given),
        }
    spread = round(statistics.pstdev(every), 2) if len(every) > 1 else None
    gaps = [one["gap"] for one in scores.values() if one["gap"] is not None]
    return {
        "viewers": len(views),
        "swiped": len(swipes),
        "swiped_at": swipes,
        "would": dict(Counter(one for view in views for one in view.would).most_common()),
        "scores": scores,
        "gap": round(statistics.fmean(gaps), 2) if gaps else None,
        "spread": spread,
        "bunched": spread is not None and spread < BUNCHED,
        "moments": shared_moments(views),
        "marks": sum(len(view.marks) for view in views),
        "dropped": sum(view.dropped for view in views),
    }
