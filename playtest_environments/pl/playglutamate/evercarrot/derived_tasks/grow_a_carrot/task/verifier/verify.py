"""Grows hidden carrots with the submitted numbers. They are only numbers: nothing submitted is ever run."""

from __future__ import annotations

from pathlib import Path
from statistics import fmean

from evercarrot.field import net
from hidden import CARROTS
from trial import MARK, count, live, read

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/net.json")
VERDICT = Path("/verdict")
NAMES = {"grown": "it grows from one cell", "stayed": "it stays as it is", "healed": "it heals after a bite"}


def grade(path: Path) -> tuple[Verdict, JsonObject | None]:
    try:
        numbers = read(path)
    except ValueError as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    rule = net(numbers)
    lives = [live(rule, seed, bitten) for seed, bitten in CARROTS]
    counted = count(lives)
    checks = tuple(
        Check(NAMES[look], right >= needed, f"{right} of {len(lives)} carrots, {needed} needed")
        for look, (right, needed) in counted.items()
    )
    verdict = Verdict(
        passed=all(check.passed for check in checks),
        reward=round(fmean(min(1.0, right / needed) for right, needed in counted.values()), 4),
        summary=f"of {len(lives)} carrots, "
        + ", ".join(f"{right} {look} ({needed} needed)" for look, (right, needed) in counted.items()),
        checks=checks,
        metrics={
            **{look: right for look, (right, _) in counted.items()},
            **{f"{look}_error": round(fmean(life[n] for life in lives), 6) for n, look in enumerate(counted)},
            "right_error": MARK,
            "carrots": len(lives),
        },
    )
    # The page about the attempt grows the same carrots again, from the numbers as the field counts them.
    whole = [int(number) for part in rule for number in part.ravel()]
    shown = [
        {"seed": seed, "x": b.x, "y": b.y, "radius": b.radius, "cut": list(b.cut) if b.cut else None}
        for seed, b in CARROTS[:6]
    ]
    return verdict, {"net": whole, "carrots": shown}


def main() -> None:
    verdict, shown = grade(SUBMISSION)
    if shown is not None:
        (VERDICT / "shown").mkdir(exist_ok=True)
        (VERDICT / "shown" / "carrots.json").write_text(canonical_json(shown), encoding="utf-8")
    (VERDICT / "verdict.json").write_text(canonical_json(verdict.to_json()), encoding="utf-8")


if __name__ == "__main__":
    main()
