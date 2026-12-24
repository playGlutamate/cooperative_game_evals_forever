"""report.md: what fits into a pull request. The first lines stand alone, and it needs no pictures."""

from __future__ import annotations

import re

from playtester.agents.interface import JsonObject
from playtester.agents.prices import money
from playtester.report.build import HAVE_OPINIONS, count, replay_in_words
from playtester.report.taste import taste_lines

SPECIAL = re.compile(r"([\\`*_{}\[\]<>#|~])")
ENDINGS = {"gave_up": "gave up", "saw_enough": "saw enough", "out_of_actions": "ran out of actions"}
BARS = "▁▂▃▄▅▆▇█"
MOST_STEPS = 30
MOST_LOG = 15  # lines


def safe(text: str) -> str:
    """Words from a game or a model, as plain text: no links, pictures, HTML, or names that get notified."""
    text = " ".join(text.split())
    # An invisible character after @ and in addresses, so that nobody is called and nothing becomes a link.
    text = text.replace("@", "@\u200b").replace("://", ":\u200b//").replace("www.", "www.\u200b")
    return SPECIAL.sub(r"\\\1", text).replace("&", "&amp;")


def code(text: str) -> str:
    """Several lines as they are. The fence is longer than any inside."""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text.rstrip()}\n{fence}"


def one_step(step: JsonObject) -> str:
    given = " ".join(f"{k}={v}" for k, v in (step.get("arguments") or {}).items())
    return f"{step['name']} {given}".strip()


def who(finding: JsonObject, data: JsonObject) -> str:
    """How many, out of how many could have said or seen it."""
    total = data["with_opinions"] if finding["basis"] == "said" else len(data["players"])
    return "" if total <= 1 else f"{len(finding['players'])} of {total} players"


def where(finding: JsonObject) -> str:
    """`1-first-timer at action 4 and 9; 2-breaker at action 7`."""
    steps: dict[str, list[str]] = {}
    for moment in finding["moments"]:
        mine = steps.setdefault(moment["player"], [])
        if str(moment["step"]) not in mine:
            mine.append(str(moment["step"]))
    return "; ".join(f"{player} at action {' and '.join(mine[:3])}" for player, mine in steps.items())


def again(finding: JsonObject) -> str:
    """What came out when the actions were repeated without a model."""
    found = finding.get("again")
    if not found or not found["tries"]:
        return "It was not tried again."
    if not found["happened"]:
        return f"The same actions were repeated {count(found['tries'], 'time')}, and it did not happen again."
    if found["happened"] < found["tries"]:
        return f"Repeated with the same actions, it happened {found['happened']} of {found['tries']} times."
    shorter = " Below is the shortest list that we found." if found["shortened"] else ""
    tries = f"{found['tries']} of {found['tries']} tries"
    return f"**It happens every time** with the same actions ({tries}).{shorter}"


def results(player: JsonObject) -> str:
    """Each kind of end, with the first time it was reached."""
    out = []
    for status, steps in _by_status(player).items():
        times = f" {len(steps)} times, first" if len(steps) > 1 else ""
        out.append(f"{'reached an end' if status == 'over' else status}{times} at action {steps[0]}")
    return ", ".join(out)


def _by_status(player: JsonObject) -> dict[str, list[int]]:
    found: dict[str, list[int]] = {}
    for outcome in player["outcomes"]:
        found.setdefault(outcome["status"], []).append(outcome["step"])
    return found


def who_played(data: JsonObject) -> str:
    agents = ", ".join(dict.fromkeys(p["agent"] for p in data["players"]))
    number = len(data["players"])
    shared = {"co-op": " together in one game", "multi": " against each other in one game"}.get(
        data["mode"], ""
    )
    if not data["with_opinions"]:
        who = f"{count(number, 'player')} without a model ({agents})"
        return f"Played by {who}{shared}, so nobody had an opinion."
    few = "One player is" if number == 1 else f"{number} players are"
    if any(p["kind"] == "outside" for p in data["players"]):
        few = f"It could have read the game's code, so what it finds easy may not be easy. {few}"
    return (
        f"Played by {count(number, 'AI player')} ({agents}){shared}. What they say is their opinion, and "
        f"they can be wrong. {few} a first look and not a survey, and an AI is not a person."
    )


REPLAY = "The same actions were played again in a fresh game, without a model. Pictures were not compared."


def markdown(data: JsonObject) -> str:
    game = " ".join(x for x in (data["game"]["name"], data["game"]["version"]) if x) or "The game"
    out = [f"## Playtest of {safe(game)}", "", f"**{data['headline']}**", "", safe(who_played(data)), ""]
    if data["segment"]:
        out += [f"Only this part of the game was played: {safe(data['segment'])}.", ""]
    if data["goal"]:
        out += [f"The goal that the players were given: {safe(data['goal'])}", ""]
    if not data["complete"]:
        out += ["This run was stopped before its end.", ""]
    if data["players_saw_state"]:
        out += ["The players could also read the game's hidden `state`, which a person cannot.", ""]
    if data.get("replay"):
        out += [f"**Replay {safe(replay_in_words(data['replay']))}.** {REPLAY}", ""]
    out += _since(data)
    if data["question"]:
        out += [f"### You asked: {safe(data['question'])}", ""]
        out += [f"- {safe(a['text'])} ({a['player']})" for a in data["answers"]] or ["Nobody answered."]
        out.append("")
    out += taste_lines(data)
    out += _feelings(data)
    measured = [f for f in data["findings"] if f["basis"] == "measured"]
    said = [f for f in data["findings"] if f["basis"] == "said"]
    if measured:
        out += ["### What happened", ""]
        for finding in measured:
            out += _measured(finding, data)
    titles = {
        "bug": "Perhaps a bug",
        "confusing": "What was confusing",
        "fun": "What was fun",
        "idea": "Ideas",
    }
    for kind, title in titles.items():
        found = [f for f in said if f["kind"] == kind]
        if found:
            out += [f"### {title}", ""]
            for finding in found:
                agreed = f" ({who(finding, data)})" if len(finding["players"]) > 1 else ""
                out.append(f"- **{safe(finding['title'])}**{agreed}: {safe(finding['detail'])}")
                out.append(f"  <sub>{where(finding)}</sub>")
            out.append("")
    out += _reviews(data)
    out += _players(data)
    return "\n".join(out).rstrip() + "\n"


def peaks(data: JsonObject, player: str) -> list[tuple[str, str, JsonObject]]:
    """The moments worth a look: a name, the scale, and what was said there."""
    said = [f for f in data["feelings"] if f["player"] == player]
    if len(said) < 2:
        return []
    found = [
        ("Best moment", "enjoyment", max(said, key=lambda f: float(f["enjoyment"]))),
        ("Worst moment", "enjoyment", min(said, key=lambda f: float(f["enjoyment"]))),
        ("Most confusing moment", "confusion", max(said, key=lambda f: float(f["confusion"]))),
    ]
    if found[0][2]["enjoyment"] == found[1][2]["enjoyment"]:
        found = found[2:]
    return [f for f in found if f[2][f[1]] > 0 or f[0] == "Worst moment"]


def _since(data: JsonObject) -> list[str]:
    from playtester.report.compare import changes

    last = data.get("since_last")
    if not last:
        return []
    out = [f"### Since the last run ({last['run']})", ""]
    out += [f"- {line}" for line in changes(last)]
    for name, title in (("new", "New"), ("still", "Still there"), ("gone", "Not seen again")):
        if last[name]:
            titles = "; ".join(
                f"{f['title'].replace('`', '')} ({f['kind'].replace('_', ' ')})" for f in last[name]
            )
            out.append(f"- {title}: {safe(titles)}")
    if len(out) == 2:
        out.append("- Nothing is different.")
    out += [f"- {warning}" for warning in last["warnings"]]
    return [*out, "", "With so few players, a difference can be chance.", ""]


def _feelings(data: JsonObject) -> list[str]:
    if not data["feelings"]:
        return []
    out = ["### How it felt", "", "From 0 (none at all) to 1 (as much as can be), as the players said it "
           "about themselves. Use it to find moments worth a look and to compare runs, not as a measure of "
           "fun: we found no study that shows that a model's score agrees with what people "
           "feel.", ""]  # fmt: skip
    if data["feelings_when"] == "after":
        out += ["The players were asked only after they had played, so these are memories. Nothing "
                "interrupted them on the way to the goal.", ""]  # fmt: skip
    out += ["| Player | Feeling | From start to end | Mean |", "|---|---|---|---|"]
    for p in data["players"]:
        said = [f for f in data["feelings"] if f["player"] == p["id"]]
        for scale in data["scales"] if said else ():
            bars = "".join(BARS[round(f[scale] * (len(BARS) - 1))] for f in said[-60:])
            out.append(f"| {p['id']} | {scale} | {bars} | {p['felt'][scale]:.2f} |")
    if sum(bool(p["felt"]) for p in data["players"]) > 1:
        out += [f"| all | {scale} | | {data['felt'][scale]:.2f} |" for scale in data["scales"]]
    out.append("")
    for p in data["players"]:
        for title, scale, felt in peaks(data, p["id"]):
            why = f": {safe(felt['note'])}" if felt["note"] else ""
            out.append(f"- {title} of {p['id']}: {scale} {felt[scale]:g} at action {felt['action']}{why}")
    missed = sum(p["feelings_missed"] for p in data["players"])
    if missed:
        out += [
            "",
            f"{count(missed, 'time')} a player was asked and gave no usable answer. Nothing was filled in.",
        ]
    return [*out, ""]


def _reviews(data: JsonObject) -> list[str]:
    """What the players wrote at the end, beside their notes."""
    out = []
    for p in data["players"]:
        for field, title in (
            ("fun", "Fun"),
            ("confusing", "Confusing"),
            ("change_first", "Would change first"),
        ):
            if text := p["review"].get(field):
                out.append(f"- {title}, {p['id']}: {safe(text)}")
    return ["### In their reviews", "", *out, ""] if out else []


def _measured(finding: JsonObject, data: JsonObject) -> list[str]:
    seen = who(finding, data)
    first = finding["detail"].splitlines()[0].replace("`", "") if finding["detail"] else ""
    # The first line of an error is its title already.
    title = finding["title"].replace("`", "")
    out = [f"- **{safe(title)}**{f' ({seen})' if seen else ''}. {safe(first)} <sub>{where(finding)}</sub>"]
    if finding["kind"] not in ("crash", "hang"):
        return [*out, ""]
    out += ["", f"  {again(finding)}", "", "  <details><summary>How to make it happen</summary>", ""]
    steps = [one_step(s) for s in finding["steps"]]
    left_out = len(steps) - MOST_STEPS
    if left_out > 0:
        steps = [f"({left_out} earlier actions are in the full report)", *steps[-MOST_STEPS:]]
    out += [code("\n".join(steps)), ""]
    if finding.get("log"):
        out += [
            "The end of the game's log:",
            "",
            code("\n".join(finding["log"].splitlines()[-MOST_LOG:])),
            "",
        ]
    return [*out, "  </details>", ""]


def _players(data: JsonObject) -> list[str]:
    out = [
        "### The players",
        "",
        "| Player | Result | Actions | Would play again | In its words |",
        "|---|---|---|---|---|",
    ]
    for p in data["players"]:
        reached = results(p)
        review = p["review"]
        liked = f"{review['play_again']} of 5" if review.get("play_again") else ""
        words = safe(review.get("summary", "")) if p["kind"] in HAVE_OPINIONS else "has no opinions"
        if p["claims_a_win"]:
            reached = f"says it won, but the game did not say so{f' ({reached})' if reached else ''}"
        cells = [
            p["id"],
            reached or ENDINGS.get(review.get("ending", ""), safe(p["ended"])),
            str(p["actions"]),
            liked,
            words or "no review",
        ]
        out.append(f"| {' | '.join(cells)} |")
    cost = data["cost"]
    if cost is None:
        out += ["", "The cost is not known."]
    elif cost:
        about = "" if cost < 0.01 else "about "
        out += ["", f"This playtest cost {about}{money(cost)}, at the API's prices."]
    return out
