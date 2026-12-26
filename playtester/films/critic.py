"""A panel of viewers sees one film, picture by picture in its order, and says what it was like.

A model that we call gets one sheet at a time, and says whether it is still there before it gets the next. So
it cannot know how the film goes on. Only when it has said what it understood does it hear by which criteria
the film is judged. By hand, nobody can check that: the task asks for it.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from playtester.agents.interface import JsonObject, Tool, UsageError
from playtester.agents.loop import Answer, Image
from playtester.agents.personas import Persona
from playtester.agents.prices import Estimate, Price
from playtester.agents.record import plain
from playtester.films import agreement, asking
from playtester.films.asking import ANSWER, PACKET, QUESTIONS, Asked, ask_by_hand, picture, read_json
from playtester.films.facts import Sheet
from playtester.films.rubric import FILM_RUBRIC, questions
from playtester.films.views import (
    GO_ON_FORM,
    REVIEW_SCHEMA,
    TELL_FORM,
    Mark,
    Shown,
    View,
    ending_of,
    fits,
    marks_of,
    scores_form,
    swipe_of,
    view_form,
    view_of,
)
from playtester.taste.criteria import Rubric
from playtester.taste.judge import Reading, Say

KIND = "review"
REVIEW_FILE = "review.json"
GO_ON, TELL, HAND_IN = "go_on", "tell", "hand_in"
MOST_REMINDERS = 3
NOTE = (
    "One model in several roles gave these answers from still pictures without sound. Nobody has shown "
    "that they agree "
    "with real viewers. Look at the moments, not at the scores."
)


def prompt_for(viewer: Persona) -> str:
    return (
        f"{asking.who(viewer)}\n"
        "The film comes to you in a feed that you scroll through on your phone. You did not ask for it.\n\n"
        "How to answer:\n"
        "- Mark what you feel, at the picture where you feel it, with the time printed above that picture. "
        "Code "
        "drops a mark whose time was never shown. Mark being bored, confused or put off as gladly as a "
        "smile, and mark "
        "nothing where you feel nothing.\n"
        "- Say what in the picture set it off, so that somebody else can find it there. Say only what is "
        "there.\n"
        "- At the first picture where you would have swiped away, say so. That is an ordinary answer. Then "
        "look at the rest all the same.\n"
        "- At the end, tell what happened in your own words. If you did not understand it, say that.\n"
        "- After that you get a few questions about the film."
    )


def questions_for(rubric: Rubric) -> str:
    start = (
        "Judge the film by these criteria. Use the whole scale: 0.5 is a film like most others in a feed. "
        "Name the times behind each score."
    )
    return questions(rubric, start, "film")


GO_ON_TOOL = Tool(
    GO_ON,
    "Say what you felt at the pictures that you have just been shown, and get the next ones.",
    GO_ON_FORM,
)
TELL_TOOL = Tool(TELL, "When the film is over: what you understood, and what you would do now.", TELL_FORM)


@dataclass(slots=True)
class Watching(Reading):
    """One viewer. It gets the first sheet with the prompt, and each other one for its answer to the last."""

    viewer: str = ""
    sheets: Sequence[Sheet] = ()
    images: Sequence[Image] = ()
    names: Sequence[str] = ()
    questions: str = ""
    seen: int = 1
    looked: bool = False  # said something about every sheet
    marks: list[Mark] = field(default_factory=list)
    dropped: int = 0
    swiped_at: float | None = None
    swiped_why: str = ""
    told: JsonObject = field(default_factory=dict)
    reminders: int = 0
    view: View | None = None

    @property
    def stamps(self) -> list[float]:
        """Of what it has been shown so far."""
        return [tile.at for sheet in self.sheets[: self.seen] for tile in sheet.tiles]

    async def call(self, tool: str, arguments: JsonObject) -> Answer:
        if self.done:
            return Answer(("You have done that already. You can stop.",), is_error=True)
        arguments = plain(arguments)
        try:
            match tool:
                case "go_on":
                    return self._go_on(arguments)
                case "tell":
                    return self._tell(arguments)
                case "hand_in":
                    return self._hand_in(arguments)
        except ValueError as error:
            return Answer((f"Nothing was taken: {error}. Correct it and call again.",), is_error=True)
        return Answer((f"There are only the tools `{GO_ON}`, `{TELL}` and `{HAND_IN}`.",), is_error=True)

    def _go_on(self, arguments: JsonObject) -> Answer:
        if self.looked:
            raise ValueError(f"the film is over, so call `{self.next}`")
        given = fits(GO_ON_FORM, arguments, "the answer")
        marks, dropped = marks_of(given["marks"], self.stamps)
        swiped_at, why = swipe_of(given, self.stamps)
        self.dropped += dropped
        known = {(m.at, m.feeling) for m in self.marks}
        self.marks += [m for m in marks if (m.at, m.feeling) not in known]
        if self.swiped_at is None:
            self.swiped_at, self.swiped_why = swiped_at, why
        if self.seen == len(self.sheets):
            self.looked = True
            return Answer((f"The film is over. Now call `{TELL}`.",))
        self.seen += 1
        return Answer((f"Pictures {self.seen} of {len(self.sheets)}:", self.images[self.seen - 1]))

    @property
    def next(self) -> str:
        return GO_ON if not self.looked else HAND_IN if self.told else TELL

    def _tell(self, arguments: JsonObject) -> Answer:
        if self.next != TELL:
            raise ValueError(f"this is not the time for it, so call `{self.next}`")
        told = fits(TELL_FORM, arguments, "the answer")
        ending_of({**told, "scores": []}, self.stamps, ())
        self.told = told
        return Answer((f"{self.questions}\n\nNow call `{HAND_IN}`.",))

    def _hand_in(self, arguments: JsonObject) -> Answer:
        if self.next != HAND_IN:
            raise ValueError(f"there is more to see or to say, so call `{self.next}` first")
        given = fits(scores_form(self.names), arguments, "the answer")
        end = ending_of({**self.told, **given}, self.stamps, self.names)
        marks = tuple(sorted(self.marks, key=lambda m: m.at))
        self.view = View(
            self.viewer,
            "",
            end.understood,
            self.swiped_at,
            self.swiped_why,
            end.would,
            marks,
            end.scores,
            self.dropped,
        )
        self.done = True
        return Answer(("Thank you. You are done and can stop.",))

    def reminder(self) -> str | None:
        if self.done or self.reminders == MOST_REMINDERS:
            return None
        self.reminders += 1
        return f"Call the tool `{self.next}` now."


def fingerprint(rubric: Rubric, viewers: Sequence[Persona]) -> str:
    """Another one means that somebody else was asked, or something else, so scores cannot be compared."""
    asked = [*(prompt_for(viewer) for viewer in viewers), questions_for(rubric)]
    return hashlib.sha256(json.dumps(asked, ensure_ascii=False).encode()).hexdigest()[:12]


def report(
    film: Shown,
    rubric: Rubric,
    asked: JsonObject,
    views: Sequence[View],
    *,
    how: str,
    missing: Sequence[str],
    cost: float | None = None,
    example: bool = False,
) -> JsonObject:
    """What stands in review.json."""
    together = agreement.of_views(views, rubric.names)
    if how != "model":  # There, every viewer is a conversation of its own.
        together["readers"] = len({view.seen_by for view in views})
    return {
        "schema": REVIEW_SCHEMA,
        **({"example": True} if example else {}),
        "film": dataclasses.asdict(film),
        "how": how,
        **asked,
        "criteria": [{"name": c.name, "title": c.title, "look_for": c.look_for} for c in rubric.criteria],
        "against": rubric.against,
        "together": together,
        "views": [dataclasses.asdict(view) for view in views],
        "missing": list(missing),
        "cost": None if cost is None else round(cost, 6),
        "note": NOTE,
    }


def _asked(rubric: Rubric, viewers: Sequence[Persona]) -> JsonObject:
    return {"panel": [v.name for v in viewers], "fingerprint": fingerprint(rubric, viewers)}


def expected_cost(film: Path, viewers: Sequence[Persona], rubric: Rubric, price: Price) -> Estimate:
    from playtester.films.media import open_film

    sheets = -(-len(asking.times_of(open_film(film).seconds)) // asking.PER_SHEET)
    longest = max(len(prompt_for(v)) for v in viewers) + len(questions_for(rubric))
    return asking.estimate([sheets] * len(viewers), longest, price, one_by_one=True)


def review(
    film: Path,
    out: Path,
    viewers: Sequence[Persona],
    *,
    model: str = "",
    price: Price | None = None,
    rubric: Rubric = FILM_RUBRIC,
    effort: str = "",
    max_cost: float = asking.MAX_COST,
    say: Say = lambda line: None,
) -> JsonObject:
    """Has a model see `film` once as each viewer, and writes review.json and the sheets into `out`."""
    reader = asking.reader_of(model, price)
    shown, sheets = asking.show(film, out, "sheet")
    images = [picture(out / sheet.file) for sheet in sheets]
    last = Tool(HAND_IN, f"After `{TELL}`: your answers to the questions that you got there.", scores_form())
    partners = [
        Watching(
            last,
            lambda _: None,
            viewer=v.name,
            sheets=sheets,
            images=images,
            names=rubric.names,
            questions=questions_for(rubric),
        )
        for v in viewers
    ]
    start = f"\n\nCall `{GO_ON}` after each sheet of pictures. There are {len(sheets)}. Here is the first:"
    asked = [
        Asked(
            v.name,
            prompt_for(v) + start,
            (GO_ON_TOOL, TELL_TOOL, last),
            partner,
            tuple(images[:1]),
            turns=2 * len(sheets) + 8,
        )
        for v, partner in zip(viewers, partners, strict=True)
    ]
    say(f"{reader.model} sees {shown.name} as {len(viewers)} viewers, {len(shown.stamps)} pictures each...")
    failed, answered, cost = asking.hold(reader, asked, effort=effort, max_cost=max_cost, say=say)
    by = ", ".join(answered) or reader.model
    views = [dataclasses.replace(p.view, seen_by=by) for p in partners if p.view]
    unknown = not cost and reader.price is None
    made = report(
        shown,
        rubric,
        _asked(rubric, viewers),
        views,
        how="model",
        missing=failed,
        cost=None if unknown else cost,
    )
    asking.write_json(out / REVIEW_FILE, made)
    return made


def write_packet(
    film: Path, folder: Path, viewers: Sequence[Persona], rubric: Rubric = FILM_RUBRIC
) -> list[Path]:
    """One folder for each viewer, for somebody who can look at pictures. Asks no model."""
    asking.new_packet(folder)
    made = []
    for viewer in viewers:
        own = folder / viewer.name
        shown, sheets = asking.show(film, own, "sheet")
        order = (
            f"Open `sheet-1.jpg` to `sheet-{len(sheets)}.jpg` one at a time, in this order. Before you "
            f"open the next, note "
            "your marks for the last one, and whether you are still there. Do not change them afterwards. "
            f"Then note `understood` and `would`. Only after that open `{QUESTIONS}`, for `scores`."
        )
        ask_by_hand(own, prompt_for(viewer), order, view_form(), questions_for(rubric))
        made.append(own)
    packet = {
        "kind": KIND,
        "film": dataclasses.asdict(shown),
        **_asked(rubric, viewers),
        "rubric": dataclasses.asdict(rubric),
    }
    asking.write_json(folder / PACKET, packet)
    return made


def read_packet(folder: Path, *, example: bool = False) -> JsonObject:
    """Checks the answers in a packet, and writes review.json beside them. A bad answer is only named."""
    packet = asking.read_packet(folder, KIND)
    film, rubric = asking.shown_from(packet["film"]), asking.rubric_from(packet["rubric"])
    views, missing = [], []
    for viewer in packet["panel"]:
        file = folder / viewer / ANSWER
        if not file.is_file():
            missing.append(f"{viewer}: no answer yet")
            continue
        try:
            views.append(view_of(plain(read_json(file)), viewer, film.stamps, rubric.names))
        except (ValueError, UsageError) as error:
            missing.append(f"{viewer}: {error}")
    if not views:
        raise UsageError(f"no answer in {folder} can be used:\n" + "\n".join(missing), f"see {ASK_HINT}")
    asked = {"panel": packet["panel"], "fingerprint": packet["fingerprint"]}
    made = report(film, rubric, asked, views, how="by hand", missing=missing, example=example)
    asking.write_json(folder / REVIEW_FILE, made)
    return made


ASK_HINT = f"{asking.ASK} in the folder of each viewer"


def overview(made: JsonObject) -> str:
    """For the terminal."""
    film, all_of = made["film"], made["together"]
    lines = ["THIS IS AN EXAMPLE, NOT A RESULT", ""] if made.get("example") else []
    lines.append(
        f"{film['name']}, {film['seconds']:g} s, seen by {all_of['viewers']} of {len(made['panel'])} viewers"
    )
    if all_of.get("readers") == 1 and all_of["viewers"] > 1:
        lines.append(
            "One session answered as all of them, so this is one opinion. That they agree means nothing."
        )
    for view in made["views"]:
        gone = (
            f"swiped at {view['swiped_at']:.2f} s: {view['swiped_why']}"
            if view["swiped_at"] is not None
            else "stayed"
        )
        lines += ["", f"{view['viewer']}: {gone}", f"  understood: {view['understood']}"]
        lines += [
            f"  {m['at']:6.2f} s  {m['feeling']:<9} {m['strength']:.1f}  {m['what']}" for m in view["marks"]
        ]
        if view["would"]:
            lines.append(f"  would: {', '.join(view['would']).replace('_', ' ')}")
    lines += ["", "What two or more viewers marked:"]
    for one in all_of["moments"]:
        felt = ", ".join(f"{name} {n}" for name, n in one["feelings"].items())
        parted = "" if one["agreed"] else "  (they disagree)"
        lines.append(
            f"  {one['from']:.2f} to {one['to']:.2f} s  {len(one['viewers'])} viewers: {felt}{parted}"
        )
    if not all_of["moments"]:
        lines.append("  nothing")
    lines += ["", f"{'':<12}mean  from  to    apart"]
    for name, one in all_of["scores"].items():
        if one["mean"] is None:
            lines.append(f"{name:<12}nobody gave a score")
            continue
        apart = "  - " if one["gap"] is None else f"{one['gap']:.2f}"
        lines.append(f"{name:<12}{one['mean']:.2f}  {one['lowest']:.2f}  {one['highest']:.2f}  {apart}")
    if all_of["bunched"]:
        lines.append(
            f"All scores lie close together (spread {all_of['spread']:.2f}): they say nothing. Use "
            f"`playtester prefer`."
        )
    if all_of["dropped"]:
        lines.append(f"{all_of['dropped']} marks dropped: they pointed at a time that was not shown.")
    lines += [f"Missing: {one}" for one in made["missing"]]
    return "\n".join([*lines, "", made["note"]])
