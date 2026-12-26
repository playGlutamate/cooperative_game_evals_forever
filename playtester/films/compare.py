"""Which of two films would viewers rather have seen? Blind, and asked both ways round.

A model is kind to everything that it scores, but between two it has to choose. The place can sway it too, so
every viewer is asked twice, with the films changed round. Only an answer that names the same film both times
counts for that film.
"""

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import json
import random
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playtester.agents.interface import JsonObject, Tool, UsageError
from playtester.agents.loop import Answer
from playtester.agents.personas import Persona
from playtester.agents.prices import Estimate, Price
from playtester.agents.record import plain
from playtester.films import agreement, asking
from playtester.films.asking import ANSWER, PACKET, QUESTIONS, Asked, ask_by_hand, picture, read_json
from playtester.films.media import open_film
from playtester.films.rubric import FILM_RUBRIC, questions
from playtester.films.views import (
    OVERALL,
    OVERALL_FORM,
    PREFERENCE_SCHEMA,
    Choice,
    Shown,
    by_criterion_form,
    choice_file_form,
    choice_of,
    fits,
)
from playtester.taste.criteria import Rubric
from playtester.taste.judge import Reading, Say

KIND = "prefer"
PREFERENCE_FILE = "preference.json"
CHOOSE, HAND_IN = "choose", "hand_in"
FILMS = ("one", "two")  # as the caller named them. A viewer only hears of a first and a second
NEITHER, UNSETTLED = "neither", "unsettled"
NOTE = (
    "One model in several roles chose from still pictures without sound, so these are not independent "
    "votes. Nobody has "
    "shown that the choice agrees with real viewers. `playtester reality` checks that, once you have their "
    "numbers."
)


@dataclass(frozen=True, slots=True)
class Ask:
    """One viewer, one way round."""

    id: str
    viewer: str
    round: int
    first: str  # `one` or `two`: which film is shown first

    @property
    def second(self) -> str:
        return FILMS[self.first == FILMS[0]]


def plan(viewers: Sequence[str], rounds: int, seed: int | None = None) -> list[Ask]:
    """Every viewer both ways round, in an order that tells nobody anything."""
    if rounds < 1:
        raise UsageError("--rounds must be 1 or more")
    dice = random.Random(seed)
    asks = list(itertools.product(viewers, range(1, rounds + 1), FILMS))
    dice.shuffle(asks)
    names = dice.sample(range(0x1000, 0x10000), len(asks))
    return [Ask(f"{name:x}", *ask) for name, ask in zip(names, asks, strict=True)]


def prompt_for(viewer: Persona) -> str:
    return (
        f"{asking.who(viewer)}\n"
        "Two short films came to you in a feed, the one after the other. Which one are you more glad to "
        "have seen?\n\n"
        "How to answer:\n"
        "- See the first film to its end, then the second. Their order means nothing. Neither do their "
        "lengths.\n"
        "- Choose as the person that you are, not as a jury. `neither` is a full answer, if you do not "
        "care or if it "
        "is close: do not look for a winner where there is none.\n"
        "- Give two to six reasons. Each one names the film, the time printed above the picture that shows "
        "it, and what "
        "is there to see. Code drops a reason whose time was not shown, and refuses a choice without a "
        "reason for it.\n"
        "- After that you get a few questions about both films."
    )


def questions_for(rubric: Rubric) -> str:
    start = (
        "Say for each of these criteria which film has more of it, or `neither`. These may differ from your "
        "choice, and your choice stays as it is."
    )
    return questions(rubric, start, "films")


CHOOSE_TOOL = Tool(CHOOSE, "Say which of the two films you choose, with your reasons.", OVERALL_FORM)
HAND_IN_TOOL = Tool(
    HAND_IN, f"After `{CHOOSE}`: your answers to the questions that you got there.", by_criterion_form()
)


@dataclass(slots=True)
class Choosing(Reading):
    """Chooses first, and only then hears by what the films are judged, so this cannot sway the choice."""

    check: Callable[[JsonObject, Sequence[str]], Choice] | None = None  # raises ValueError
    names: Sequence[str] = ()
    questions: str = ""
    chosen: JsonObject = field(default_factory=dict)
    choice: Choice | None = None
    reminders: int = 0

    @property
    def next(self) -> str:
        return HAND_IN if self.chosen else CHOOSE

    async def call(self, tool: str, arguments: JsonObject) -> Answer:
        assert self.check
        if self.done:
            return Answer(("You have done that already. You can stop.",), is_error=True)
        if tool != self.next:
            return Answer((f"Nothing was taken: call `{self.next}` now.",), is_error=True)
        arguments = plain(arguments)
        try:
            if tool == CHOOSE:
                given = fits(OVERALL_FORM, arguments, "the answer")
                self.check({**given, "by_criterion": []}, ())
                self.chosen = given
                return Answer((f"{self.questions}\n\nNow call `{HAND_IN}`.",))
            given = fits(by_criterion_form(self.names), arguments, "the answer")
            self.choice = self.check({**self.chosen, **given}, self.names)
        except ValueError as error:
            return Answer((f"Nothing was taken: {error}. Correct it and call again.",), is_error=True)
        self.done = True
        return Answer(("Thank you. You are done and can stop.",))

    def reminder(self) -> str | None:
        if self.done or self.reminders == 2:
            return None
        self.reminders += 1
        return f"Call the tool `{self.next}` now."


def fingerprint(rubric: Rubric, viewers: Sequence[Persona]) -> str:
    asked = [*(prompt_for(viewer) for viewer in viewers), questions_for(rubric)]
    return hashlib.sha256(json.dumps(asked, ensure_ascii=False).encode()).hexdigest()[:12]


# Adding up


def _settle(ask_choices: Sequence[tuple[Ask, str]]) -> str:
    """What a viewer means who was asked both ways round: a film, neither, or unsettled."""
    meant = {{"first": ask.first, "second": ask.second}.get(choice, NEITHER) for ask, choice in ask_choices}
    return meant.pop() if len(meant) == 1 else UNSETTLED


def add_up(asks: Sequence[Ask], choices: dict[str, Choice], names: Sequence[str]) -> JsonObject:
    """`one` or `two` wins if more than half of all votes named it both ways round. Otherwise nobody does."""
    votes: dict[tuple[str, int], list[Ask]] = {}
    for ask in asks:
        if ask.id in choices:
            votes.setdefault((ask.viewer, ask.round), []).append(ask)
    whole = {who: both for who, both in sorted(votes.items()) if len(both) == 2}
    questions: dict[str, Any] = {}
    for name in (OVERALL, *names):
        settled = [_settle([(a, choices[a.id].chosen[name]) for a in both]) for both in whole.values()]
        counts = Counter(settled)
        winner = next((film for film in FILMS if counts[film] * 2 > len(settled)), None)
        questions[name] = {
            "winner": winner,
            **{kind: counts[kind] for kind in (*FILMS, NEITHER, UNSETTLED)},
            "alike": agreement.pairs_alike(settled),
        }
    given = [choices[a.id].chosen[OVERALL] for both in whole.values() for a in both]
    decided = [choice for choice in given if choice != NEITHER]
    return {
        "votes": len(whole),
        "questions": questions,
        "same_both_ways": agreement.share(
            sum(questions[OVERALL][kind] for kind in (*FILMS, NEITHER)), len(whole)
        ),
        "chose_the_first": agreement.share(decided.count("first"), len(decided)),
        "asked_one_way_only": len(votes) - len(whole),
        # Who has seen both ways round in one session may only repeat itself.
        "same_reader_both_ways": sum(
            len({choices[a.id].seen_by for a in both}) == 1 for both in whole.values()
        ),
        "dropped": sum(choice.dropped for choice in choices.values()),
    }


def report(
    films: Sequence[Shown],
    rubric: Rubric,
    asked: JsonObject,
    asks: Sequence[Ask],
    choices: dict[str, Choice],
    *,
    how: str,
    missing: Sequence[str],
    cost: float | None = None,
    example: bool = False,
) -> JsonObject:
    """What stands in preference.json."""
    answers = []
    for ask in asks:
        if ask.id in choices:
            made = dataclasses.asdict(choices[ask.id])
            made["reasons"] = [{**r, "film": getattr(ask, r["film"])} for r in made["reasons"]]
            answers.append({"round": ask.round, "shown_first": ask.first, **made})
    together = add_up(asks, choices, rubric.names)
    if how == "model":  # Every question is a conversation of its own.
        together["same_reader_both_ways"] = 0
    else:
        together["readers"] = len({choice.seen_by for choice in choices.values()})
    return {
        "schema": PREFERENCE_SCHEMA,
        **({"example": True} if example else {}),
        "films": dict(zip(FILMS, map(dataclasses.asdict, films), strict=True)),
        "same_film": films[0].sha256 == films[1].sha256,
        "how": how,
        **asked,
        "criteria": [{"name": c.name, "title": c.title, "look_for": c.look_for} for c in rubric.criteria],
        "against": rubric.against,
        "together": together,
        "answers": sorted(answers, key=lambda a: (a["viewer"], a["round"], a["shown_first"])),
        "missing": list(missing),
        "cost": None if cost is None else round(cost, 6),
        "note": NOTE,
    }


def _asked(rubric: Rubric, viewers: Sequence[Persona], rounds: int) -> JsonObject:
    return {"panel": [v.name for v in viewers], "rounds": rounds, "fingerprint": fingerprint(rubric, viewers)}


# By a model


def expected_cost(
    films: tuple[Path, Path], viewers: Sequence[Persona], rounds: int, rubric: Rubric, price: Price
) -> Estimate:
    sheets = sum(-(-len(asking.times_of(open_film(f).seconds)) // asking.PER_SHEET) for f in films)
    longest = max(len(prompt_for(v)) for v in viewers) + len(questions_for(rubric))
    return asking.estimate([sheets] * (len(viewers) * rounds * 2), longest, price, one_by_one=False)


def prefer(
    films: tuple[Path, Path],
    out: Path,
    viewers: Sequence[Persona],
    *,
    rounds: int = 1,
    seed: int | None = None,
    model: str = "",
    price: Price | None = None,
    rubric: Rubric = FILM_RUBRIC,
    effort: str = "",
    max_cost: float = asking.MAX_COST,
    say: Say = lambda line: None,
) -> JsonObject:
    """Asks every viewer both ways round, each in a new conversation, and writes preference.json."""
    reader = asking.reader_of(model, price)
    asks = plan([v.name for v in viewers], rounds, seed)
    shown = {name: asking.show(film, out, name) for name, film in zip(FILMS, films, strict=True)}
    images = {name: tuple(picture(out / s.file) for s in sheets) for name, (_, sheets) in shown.items()}
    by_name = {v.name: v for v in viewers}
    asked = []
    partners: dict[str, Choosing] = {}
    for ask in asks:

        def check(given: JsonObject, names: Sequence[str], ask: Ask = ask) -> Choice:
            stamps = (shown[ask.first][0].stamps, shown[ask.second][0].stamps)
            return choice_of(given, ask.viewer, stamps, names, reader.model)

        first, second = images[ask.first], images[ask.second]
        prompt = (
            f"{prompt_for(by_name[ask.viewer])}\n\n"
            f"{len(first) + len(second)} sheets of pictures follow. The first {len(first)} are the first "
            f"film, the "
            f"other {len(second)} are the second film. Look at all of them, then call `{CHOOSE}` once."
        )
        where = f"{ask.viewer}, round {ask.round}, film {ask.first} first"
        partners[ask.id] = Choosing(
            HAND_IN_TOOL,
            lambda _: None,
            check=check,
            names=rubric.names,
            questions=questions_for(rubric),
        )
        tools = (CHOOSE_TOOL, HAND_IN_TOOL)
        asked.append(Asked(where, prompt, tools, partners[ask.id], first + second, turns=8))
    say(f"{reader.model} compares them as {len(viewers)} viewers, {len(asks)} questions...")
    failed, answered, cost = asking.hold(reader, asked, effort=effort, max_cost=max_cost, say=say)
    by = ", ".join(answered) or reader.model
    choices = {
        name: dataclasses.replace(partner.choice, seen_by=by)
        for name, partner in partners.items()
        if partner.choice
    }
    unknown = not cost and reader.price is None
    made = report(
        [shown[name][0] for name in FILMS],
        rubric,
        _asked(rubric, viewers, rounds),
        asks,
        choices,
        how="model",
        missing=failed,
        cost=None if unknown else cost,
    )
    asking.write_json(out / PREFERENCE_FILE, made)
    return made


# By hand


def write_packet(
    films: tuple[Path, Path],
    folder: Path,
    viewers: Sequence[Persona],
    *,
    rounds: int = 1,
    seed: int | None = None,
    rubric: Rubric = FILM_RUBRIC,
) -> list[Path]:
    """One folder for each question, for somebody who can look at pictures. Asks no model."""
    asks = plan([v.name for v in viewers], rounds, seed)
    asking.new_packet(folder)
    by_name, of = {v.name: v for v in viewers}, dict(zip(FILMS, films, strict=True))
    shown: dict[str, Shown] = {}
    made = []
    for ask in asks:
        own = folder / ask.id
        shown[ask.first], first = asking.show(of[ask.first], own, "first")
        shown[ask.second], second = asking.show(of[ask.second], own, "second")
        order = (
            f"Open `first-1.jpg` to `first-{len(first)}.jpg` in this order, then `second-1.jpg` to "
            f"`second-{len(second)}.jpg`. A session that has already answered another folder of this "
            f"packet should not "
            "answer this one: it would repeat itself. Note `overall`, `why` and `reasons`. Only after that "
            f"open `{QUESTIONS}`, for `by_criterion`, and do not change your choice any more."
        )
        prompt = prompt_for(by_name[ask.viewer])
        ask_by_hand(own, prompt, order, choice_file_form(), questions_for(rubric))
        made.append(own)
    packet = {
        "kind": KIND,
        "films": {name: dataclasses.asdict(shown[name]) for name in FILMS},
        **_asked(rubric, viewers, rounds),
        "asks": [dataclasses.asdict(ask) for ask in asks],
        "rubric": dataclasses.asdict(rubric),
    }
    asking.write_json(folder / PACKET, packet)
    return made


def read_packet(folder: Path, *, example: bool = False) -> JsonObject:
    """Checks the answers in a packet, and writes preference.json beside them."""
    packet = asking.read_packet(folder, KIND)
    films = {name: asking.shown_from(packet["films"][name]) for name in FILMS}
    rubric = asking.rubric_from(packet["rubric"])
    asks = [Ask(**ask) for ask in packet["asks"]]
    choices: dict[str, Choice] = {}
    missing = []
    for ask in asks:
        file = folder / ask.id / ANSWER
        if not file.is_file():
            missing.append(f"{ask.id}: no answer yet")
            continue
        try:
            stamps = (films[ask.first].stamps, films[ask.second].stamps)
            choices[ask.id] = choice_of(plain(read_json(file)), ask.viewer, stamps, rubric.names)
        except (ValueError, UsageError) as error:
            missing.append(f"{ask.id}: {error}")
    if not choices:
        raise UsageError(
            f"no answer in {folder} can be used:\n" + "\n".join(missing),
            f"see {asking.ASK} in each of its folders",
        )
    asked = {key: packet[key] for key in ("panel", "rounds", "fingerprint")}
    made = report(
        [films[name] for name in FILMS],
        rubric,
        asked,
        asks,
        choices,
        how="by hand",
        missing=missing,
        example=example,
    )
    asking.write_json(folder / PREFERENCE_FILE, made)
    return made


def overview(made: JsonObject) -> str:
    """For the terminal."""
    names = {name: made["films"][name]["name"] for name in FILMS}
    if names["one"] == names["two"]:
        names = {name: f"{name} ({title})" for name, title in names.items()}
    all_of = made["together"]
    lines = ["THIS IS AN EXAMPLE, NOT A RESULT", ""] if made.get("example") else []
    lines += [f"one: {made['films']['one']['name']}", f"two: {made['films']['two']['name']}", ""]
    main = all_of["questions"][OVERALL]
    if made["same_film"]:
        lines.append("Both are the same file, so every vote for one of them is noise.")
    if main["winner"]:
        lines.append(
            f"{names[main['winner']]}: {main[main['winner']]} of {all_of['votes']} votes, both ways round."
        )
    else:
        lines.append(f"No winner in {all_of['votes']} votes.")
    lines += ["", f"{'':<12}one  two  neither  unsettled  winner"]
    for name, one in all_of["questions"].items():
        counts = f"{one['one']:>3}  {one['two']:>3}  {one['neither']:>7}  {one['unsettled']:>9}"
        lines.append(f"{name:<12}{counts}  {one['winner'] or '-'}")
    lines.append("")
    if all_of["same_both_ways"] is not None:
        lines.append(
            f"Same answer both ways round: {all_of['same_both_ways']:.0%}. Below 100%, the place decided too."
        )
    if all_of["chose_the_first"] is not None:
        lines.append(
            f"Chose the film that came first: {all_of['chose_the_first']:.0%}. Without a habit it is 50%."
        )
    if main["alike"] is not None:
        lines.append(f"Two viewers gave the same answer in {main['alike']:.0%} of all pairs of viewers.")
    if all_of.get("readers") == 1 and all_of["votes"] > 1:
        lines.append(f"One session gave all answers, so this is one opinion and not {all_of['votes']} votes.")
    if all_of["same_reader_both_ways"]:
        lines.append(
            f"{all_of['same_reader_both_ways']} votes had one session for both ways round, so it "
            f"may only "
            "repeat itself."
        )
    if all_of["asked_one_way_only"]:
        lines.append(f"{all_of['asked_one_way_only']} votes do not count: they have only one way round.")
    for film in FILMS:
        lines += ["", f"{film}:"]
        said = sorted(
            (r["at"], r["speaks"], r["what"], a["viewer"])
            for a in made["answers"]
            for r in a["reasons"]
            if r["film"] == film
        )
        lines += [
            f"  {at:6.2f} s  {'+' if speaks == 'for' else '-'} {what} ({viewer})"
            for at, speaks, what, viewer in said
        ]
    if all_of["dropped"]:
        lines.append(f"{all_of['dropped']} reasons dropped: they pointed at a time that was not shown.")
    lines += [f"Missing: {one}" for one in made["missing"]]
    return "\n".join([*lines, "", made["note"]])
