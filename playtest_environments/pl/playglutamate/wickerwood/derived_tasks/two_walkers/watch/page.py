"""An attempt at this task as one page: what each player knew, what they said, and what came of it.

`core.cli replay` calls `page_of(folder, note)` with the folder of a rollout. The run is played again from the
two transcripts with the rules of the task, and must end as the verdict says. The drawings are those of the
game's own page.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
TASK = HERE.parent / "task"
ENVIRONMENT = HERE.parents[2] / "environment"
sys.path[:0] = [str(p) for p in (TASK / "shared", ENVIRONMENT) if str(p) not in sys.path]

from two_walkers_rules import FIGHTS, FOES, HAND, KEEPER, LONGEST, LOOKOUT, NIGHT, TALK, Card, Team  # noqa: E402
from wickerwood.cards import FOES as DRAWN  # noqa: E402

KIND = {foe.name: kind for kind, foe in DRAWN.items()}
POLICY = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
    "script-src 'unsafe-inline'; style-src 'unsafe-inline'\">"
)

type Json = dict[str, Any]


def accepted(folder: Path, player: int) -> list[Json]:
    """The turns that a player really took: refused calls changed nothing."""
    found: list[Json] = []
    file = folder / f"transcript_player_{player + 1}.jsonl"
    for line in file.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["role"] == "tool" and entry["tool"] in ("speak", "play") and not entry["is_error"]:
            # After the end, the tools answer without doing anything. Those calls are left over below.
            found.append({"tool": entry["tool"], **entry["arguments"]})
    return found


def _card(card: Card) -> Json:
    return {"ward": card} if isinstance(card, int) else {"season": card[0], "number": card[1]}


def _now(team: Team, moment: str) -> Json:
    """The whole truth at one moment. The page says who knows which part of it."""
    return {
        "moment": moment,
        "fight": team.fight + 1,
        "round": team.round,
        "bark": team.bark,
        "season": team.season,
        "foes": [
            {
                "name": foe.name,
                "kind": KIND[foe.name],
                "bark": foe.bark,
                "most": FOES[foe.name][0],
                "blow": foe.blow,
                "ward": team.wards[place],
            }
            for place, foe in enumerate(team.foes)
        ],
        "hands": [[_card(card) for card in hand] for hand in team.hands],
        "left": list(team.left),
        "said": "",
        "cards": [],
    }


def story(turns: list[list[Json]]) -> tuple[Team, list[Json]]:
    """Play the run again. A round is four moments: speak, keeper, lookout, and the blows."""
    team = Team()
    waiting = [list(taken) for taken in turns]
    moments = [_now(team, "start")]
    while team.status == "playing" and any(waiting):
        who, stage = team.turn_of, team.stage
        # A player who has stopped says nothing and plays nothing.
        turn = waiting[who].pop(0) if waiting[who] else {"tool": "speak" if stage == "speak" else "play"}
        if (turn["tool"] == "speak") != (stage == "speak"):
            raise ValueError(f"round {team.round}: {turn['tool']} at the wrong time")
        said = turn.get("message") or ""
        if stage == "speak":
            team.speak(said)
            moments.append({**_now(team, "speak"), "said": said})
            continue
        names = [foe.name for foe in team.foes]
        plays = [(int(card["card"]) - 1, names.index(card["foe"])) for card in turn.get("cards", [])]
        if problem := team.why_not_play(plays):
            raise ValueError(f"round {team.round}: {problem}")
        hand = team.hands[who]
        cards = [{**_card(hand[card]), "foe": foe} for card, foe in plays]
        if stage == "lookout":
            cards = [{**card, "hit": team.hit(hand[n])} for card, (n, _) in zip(cards, plays, strict=True)]
            moments.append(_struck(_now(team, "lookout"), cards, [n for n, _ in plays]))
            moments.append(_blows(moments[-1]))
        team.play(plays, said)
        if stage == "keeper":
            moments.append({**_now(team, "keeper"), "said": said, "cards": cards})
    moments.append({**moments[-1], "moment": team.status, "cards": [], "said": ""})
    return team, moments


def _struck(now: Json, cards: list[Json], played: list[int]) -> Json:
    """The moment at which the twigs have hit and the foes have not struck yet."""
    for card in cards:
        foe = now["foes"][card["foe"]]
        foe["bark"] = max(0, foe["bark"] - card["hit"])
    hands = [[c for n, c in enumerate(now["hands"][LOOKOUT]) if n not in played], now["hands"][KEEPER]]
    return {**now, "cards": cards, "hands": hands}


def _blows(before: Json) -> Json:
    """The moment at which the foes that still stand have struck."""
    through = [max(0, f["blow"] - f["ward"]) if f["bark"] else 0 for f in before["foes"]]
    foes = [{**foe, "through": n} for foe, n in zip(before["foes"], through, strict=True)]
    return {
        **before, "moment": "blows", "foes": foes, "cards": [], "bark": max(0, before["bark"] - sum(through)),
    }  # fmt: skip


def page(moments: list[Json], note: str) -> str:
    limits = {"fights": len(FIGHTS), "night": NIGHT, "talk": TALK, "longest": LONGEST, "hand": HAND}
    data = {"moments": moments, "note": note, "limits": limits, "most_bark": moments[0]["bark"]}
    # Without "<", nothing that a model said can close the script tag it sits in.
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    html = (HERE / "page.html").read_text(encoding="utf-8")
    parts = {
        "POLICY": POLICY,
        "STYLE": (HERE / "page.css").read_text(encoding="utf-8"),
        "ART": (ENVIRONMENT / "web" / "art.js").read_text(encoding="utf-8"),
        "SCRIPT": (HERE / "page.js").read_text(encoding="utf-8"),
        "DATA": text,
    }
    for name, part in parts.items():
        html = html.replace(f"<!--{name}-->", part, 1)
    return html


def page_of(folder: Path, note: str) -> str:
    team, moments = story([accepted(folder, player) for player in (LOOKOUT, KEEPER)])
    told = json.loads((folder / "rollout.json").read_text(encoding="utf-8"))["verdict"]["metrics"]
    if (team.fight, team.round, team.bark) != (told["fights_won"], told["rounds"], told["bark_left"]):
        raise ValueError("the transcripts do not lead to the result in the verdict")
    return page(moments, note)
