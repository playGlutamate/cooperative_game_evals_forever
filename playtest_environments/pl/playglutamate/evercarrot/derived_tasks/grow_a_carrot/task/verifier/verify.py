"""Grows hidden carrots with the submitted numbers. They are only numbers: nothing submitted is ever run."""

from __future__ import annotations

from pathlib import Path
from statistics import fmean

from evercarrot.field import net
from hidden import CARROTS
from trial import MARK, earned, live, read

from interfaces import Check, Verdict, canonical_json
from interfaces.serialization import JsonObject

SUBMISSION = Path("/submission/net.json")
VERDICT = Path("/verdict")
LOOKS = ("grown", "stayed", "healed")
NAMES = ("it grows from one cell", "it stays as it is", "it heals after a bite")


def grade(path: Path) -> tuple[Verdict, JsonObject | None]:
    try:
        numbers = read(path)
    except ValueError as error:
        return Verdict(passed=False, reward=0.0, summary=str(error)), None
    rule = net(numbers)
    lives = [live(rule, seed, bitten) for seed, bitten in CARROTS]
    wrong = {look: fmean(life[n] for life in lives) for n, look in enumerate(LOOKS)}
    checks = tuple(
        Check(name, wrong[look] <= MARK, f"error {wrong[look]:.4f}, at most {MARK:g}")
        for name, look in zip(NAMES, LOOKS, strict=True)
    )
    verdict = Verdict(
        passed=all(check.passed for check in checks),
        reward=round(fmean(earned(wrong[look]) for look in LOOKS), 4),
        summary=", ".join(f"{look} {wrong[look]:.4f}" for look in LOOKS)
        + f": the errors of {len(lives)} carrots. {MARK:g} or less passes",
        checks=checks,
        metrics={
            **{look: round(value, 6) for look, value in wrong.items()},
            "healed_worst": round(max(life[2] for life in lives), 6),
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
