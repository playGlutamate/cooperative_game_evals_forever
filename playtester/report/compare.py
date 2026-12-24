"""Two runs side by side, before and after a change. Few players prove little, and the result says so."""

from __future__ import annotations

from statistics import median

from playtester.agents.interface import JsonObject
from playtester.agents.session import FEELINGS
from playtester.report.build import NUMBERS, count, same_topic
from playtester.report.markdown import safe

SCHEMA = "playtester-comparison/1"
MEASURED_LIKE = {"crash", "hang", "problem", "no_effect", "no_start"}


def same_finding(a: JsonObject, b: JsonObject) -> bool:
    if a["basis"] != b["basis"] or a["kind"] != b["kind"]:
        return False
    if a["kind"] in MEASURED_LIKE:
        crash = a["kind"] in ("crash", "hang")
        key = "title" if not crash else "detail"
        return bool(
            NUMBERS.sub("#", a[key]) == NUMBERS.sub("#", b[key]) and (not crash or a["title"] == b["title"])
        )
    if a["basis"] == "measured":
        return True
    return same_topic({"about": a["title"], "text": a["detail"]}, {"about": b["title"], "text": b["detail"]})


def numbers(data: JsonObject) -> JsonObject:
    players = data["players"]
    wins = [min(o["step"] for o in p["outcomes"] if o["status"] == "won") for p in players
            if any(o["status"] == "won" for o in p["outcomes"])]  # fmt: skip
    again = [p["review"]["play_again"] for p in players if p["review"].get("play_again")]
    acted = sum(p["actions"] for p in players)
    return {
        "players": len(players),
        # A game that never says who won has no number here. 0 would be a claim.
        "won": len(wins)
        if any(o["status"] in ("won", "lost") for p in players for o in p["outcomes"])
        else None,
        "gave_up": sum(p["review"].get("ending") == "gave_up" for p in players),
        "actions_to_win": median(wins) if wins else None,
        "refused_share": round(sum(p["refused"] for p in players) / acted, 3) if acted else None,
        "longest_quiet": max((p["longest_quiet"]["actions"] for p in players), default=0),
        **{scale: data["felt"].get(scale) for scale in FEELINGS},
        "play_again": round(sum(again) / len(again), 1) if again else None,
    }


def compare(before: JsonObject, after: JsonObject) -> JsonObject:
    left = list(after["findings"])
    gone, still = [], []
    for finding in before["findings"]:
        match = next((f for f in left if same_finding(finding, f)), None)
        if match is None:
            gone.append(finding)
        else:
            left.remove(match)
            still.append({"before": finding, "after": match})
    return {
        "schema": SCHEMA,
        "before": {"run": before["run"], "game": before["game"], "numbers": numbers(before)},
        "after": {"run": after["run"], "game": after["game"], "numbers": numbers(after)},
        "alike": _alike(before, after),
        "gone": gone,
        "still": still,
        "new": left,
    }


def _short(findings: list[JsonObject]) -> list[JsonObject]:
    return [{k: f[k] for k in ("kind", "basis", "title")} for f in findings]


def since(before: JsonObject, after: JsonObject) -> JsonObject:
    """What has changed since an earlier run, in short, for the top of the report of the later one."""
    whole = compare(before, after)
    return {
        "run": before["run"],
        "numbers": {"before": whole["before"]["numbers"], "after": whole["after"]["numbers"]},
        "gone": _short(whole["gone"]),
        "still": _short([s["after"] for s in whole["still"]]),
        "new": _short(whole["new"]),
        "warnings": whole["alike"],
    }


def goal_of(data: JsonObject) -> str:
    """Its name in playtester.toml, or empty: goals in words change too often to tell runs apart."""
    return str((data.get("goal") or {}).get("name") or "")


def comparable(before: JsonObject, after: JsonObject) -> bool:
    """The same game, with the same players and the same goal. Anything else would compare those."""

    def of(data: JsonObject) -> tuple[str, str, str, list[tuple[str, str]]]:
        players = sorted((p["persona"], p["agent"]) for p in data["players"])
        return data["game"]["name"], data.get("mode", "single"), goal_of(data), players

    return of(before) == of(after) and any(p["actions"] for p in before["players"])


def changes(since_last: JsonObject) -> list[str]:
    """`Enjoyment 0.41 -> 0.62`, for the numbers that both runs have and that differ."""
    before, after = since_last["numbers"]["before"], since_last["numbers"]["after"]
    out = []
    for name, title in ROWS:
        old, new = before.get(name), after.get(name)
        if name != "players" and old is not None and new is not None and _cell(name, old) != _cell(name, new):
            out.append(f"{title}: {_cell(name, old)} → {_cell(name, new)}")
    return out


def _alike(before: JsonObject, after: JsonObject) -> list[str]:
    """What else is different between the two runs, and could explain a difference as well."""

    def line_up(data: JsonObject) -> list[tuple[str, str]]:
        return sorted((p["persona"], p["agent"]) for p in data["players"])

    warnings = []
    if before["game"]["name"] != after["game"]["name"]:
        warnings.append("They are runs of two different games.")
    if line_up(before) != line_up(after):
        warnings.append("Different players took part, so the players can be the reason for a difference.")
    if goal_of(before) != goal_of(after):
        warnings.append("The goals were different, so the players saw different parts of the game.")
    if before["limits"] != after["limits"]:
        warnings.append("The limits were different.")
    if before["seed"] != after["seed"]:
        warnings.append("The seeds were different, so chance can be the reason.")
    if before.get("feelings_when", "during") != after.get("feelings_when", "during"):
        warnings.append(
            "In one run the players said how they felt while they played, in the other only afterwards. "
            "Do not compare those numbers."
        )
    return warnings


ROWS = (
    ("players", "Players"),
    ("won", "Won"),
    ("gave_up", "Gave up"),
    ("actions_to_win", "Actions until the win (median)"),
    ("refused_share", "Refused actions"),
    ("longest_quiet", "Most actions without anything new"),
    ("enjoyment", "Enjoyment, 0 to 1 (mean)"),
    ("confusion", "Confusion, 0 to 1 (mean)"),
    ("play_again", "Would play again, of 5 (mean)"),
)


def _cell(name: str, value: float | None) -> str:
    if value is None:
        return "–"
    return f"{100 * value:.0f}%" if name == "refused_share" else f"{round(value, 2):g}"


def markdown(data: JsonObject) -> str:
    before, after = data["before"], data["after"]
    crashes = [sum(f["kind"] in ("crash", "hang") for f in data[k]) for k in ("gone", "new")]
    crashes.insert(1, sum(s["after"]["kind"] in ("crash", "hang") for s in data["still"]))
    out = [f"## Before and after: {safe(after['game']['name'])}", ""]
    few = f"With {before['numbers']['players']} and {after['numbers']['players']} players"
    failed = f"{crashes[0]} not seen again, {crashes[1]} still there, {crashes[2]} new"
    out += [
        f"**{count(len(data['gone']), 'finding')} did not come up again, {len(data['still'])} still there, "
        f"{len(data['new'])} new.** Crashes and hangs: {failed}.",
        "",
        f'{few}, a difference can be chance. "Not seen again" does not prove that something is fixed.',
        "",
    ]
    out += [f"- {w}" for w in data["alike"]] + ([""] if data["alike"] else [])
    out += [f"| | Before: {before['run']} | After: {after['run']} |", "|---|---|---|"]
    for name, title in ROWS:
        cells = [_cell(name, side["numbers"][name]) for side in (before, after)]
        out.append(f"| {title} | {cells[0]} | {cells[1]} |")
    out.append("")
    for title, findings in (
        ("New", data["new"]),
        ("Still there", [s["after"] for s in data["still"]]),
        ("Not seen again", data["gone"]),
    ):
        if findings:
            out += [f"### {title}", ""]
            for f in findings:
                kind = f["kind"].replace("_", " ")
                basis = "measured" if f["basis"] == "measured" else "said"
                out.append(f"- {kind}, {basis}: {safe(f['title'].replace('`', ''))}")
            out.append("")
    retry = [f for f in data["gone"] if f["kind"] in ("crash", "hang") and f.get("again")]
    if retry:
        out += ["To see if a crash is really gone, repeat its actions:", "", "```bash"]
        for f in retry:
            seed = "" if f["again"].get("seed") is None else f" --seed {f['again']['seed']}"
            out.append(
                f"playtester run --agent script:.playtester/runs/{before['run']}/{f['again']['file']}{seed}"
            )
        out += ["```", ""]
    return "\n".join(out).rstrip() + "\n"
