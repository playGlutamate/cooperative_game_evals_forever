"""Viewers of films: what they are shown, which of their marks count, and how two films are compared.

The films are drawn here, and a script plays the model. Nothing below says anything about a real film.
"""

import dataclasses
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from playtester.agents.interface import PlayerError, UsageError
from playtester.cli import run as cli
from playtester.films import agreement, asking, compare, critic, reality, viewers
from playtester.films.rubric import FILM_RUBRIC
from playtester.films.views import OVERALL, Choice, View, choice_of, marks_of, stamp_of, view_of
from playtester.taste.rubric import load_rubric
from tests.playtester.fake_model import FakeModel, call, says

NAMES = FILM_RUBRIC.names
needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="no ffmpeg was found"
)


def draw(path: Path, colour: str, seconds: int = 4) -> Path:
    """A square that crosses a plain picture."""
    graph = (
        f"color={colour}:s=90x160:r=10:d={seconds}[a];color=white:s=20x20:r=10:d={seconds}[b];"
        "[a][b]overlay=x=t*10:y=60"
    )
    command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", graph, "-pix_fmt", "yuv420p", "-y", str(path)]
    subprocess.run(command, check=True, timeout=60)
    return path


@pytest.fixture(scope="module")
def films(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    folder = tmp_path_factory.mktemp("films")
    return draw(folder / "secret-red.mp4", "red"), draw(folder / "secret-blue.mp4", "blue", 5)


@pytest.fixture
def server(monkeypatch):
    def start(brain, **more) -> FakeModel:
        model = FakeModel(brain, **more)
        monkeypatch.setenv("OPENAI_BASE_URL", model.url)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        return model

    return start


def mark(at: float, feeling: str = "smile", what: str = "The square hops.") -> dict:
    return {"at": at, "feeling": feeling, "strength": 0.5, "what": what}


def scores(at: float = 0.0, score: float = 0.5) -> list[dict]:
    return [{"criterion": n, "shown": True, "score": score, "why": "It moves.", "at": [at]} for n in NAMES]


def ending(**more) -> dict:
    return {"understood": "A square crosses.", "would": ["like"], "scores": scores()} | more


def chose(overall: str, at: float = 0.0, **more) -> dict:
    film = "first" if overall == "neither" else overall
    reasons = [{"film": film, "at": at, "speaks": "for", "what": "The square."}]
    by = [{"criterion": n, "choice": overall} for n in NAMES]
    return {"overall": overall, "why": "It is so.", "reasons": reasons, "by_criterion": by} | more


def part(whole: dict, *names: str) -> dict:
    return {name: whole[name] for name in names}


# What counts


def test_a_mark_counts_only_at_a_time_that_was_shown() -> None:
    given = [mark(1.5), mark(0.5, "bored"), mark(0.5, "bored"), mark(0.6), mark(99), mark(1.0, what=" ")]
    kept, dropped = marks_of(given, [0.5, 1.0, 1.5])
    assert [(m.at, m.feeling) for m in kept] == [(0.5, "bored"), (1.5, "smile")]
    assert dropped == 3
    assert stamp_of(0.333, [0.33]) == 0.33 and stamp_of(0.34, [0.33]) is None and stamp_of(1, []) is None


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"swiped_at": 0.7, "swiped_why": "Dull."}, "no picture"),
        ({"swiped_at": 0.5}, "needs `swiped_why`"),
        ({"scores": scores()[1:]}, "no score for hook"),
        ({"scores": [*scores(), scores()[0]]}, "two scores for hook"),
        ({"scores": scores(at=7)}, "points at no picture"),
        ({"scores": [scores()[0] | {"score": None}, *scores()[1:]]}, "hook has no score"),
        ({"scores": [scores()[0] | {"score": 7}, *scores()[1:]]}, "from 0 to 1"),
        ({"would": ["buy_a_house"]}, "`would` cannot hold"),
        ({"understood": " "}, "`understood` is empty"),
        ({"marks": [mark(0.0) | {"feeling": "hungry"}]}, "must be one of"),
        ({"marks": ["nice"]}, "mark 0 is not an object"),
        ({"stars": 5}, "no field `stars`"),
        ({"seen_by": None}, "`seen_by` is missing"),
    ],
)
def test_a_view_that_does_not_fit_is_refused_with_its_reason(change: dict, problem: str) -> None:
    good = {"seen_by": "a script", "marks": [mark(0.5)], **ending()}
    assert view_of(good, "one", [0.0, 0.5], NAMES).marks[0].at == 0.5
    with pytest.raises(ValueError, match=re.escape(problem)):
        view_of(good | change, "one", [0.0, 0.5], NAMES)


def test_a_choice_needs_a_reason_that_speaks_for_it() -> None:
    stamps = ((0.0, 0.5), (0.0, 0.75))
    against = {"film": "second", "at": 0.75, "speaks": "against", "what": "It ends."}

    def take(**given) -> Choice:
        return choice_of(given, "one", stamps, NAMES, "a script")

    assert take(**chose("neither", reasons=[])).chosen[OVERALL] == "neither"
    assert take(**chose("first", reasons=[against])).reasons[0].speaks == "against"
    for reasons in ([], [against | {"at": 0.5}], [against | {"speaks": "for"}]):
        with pytest.raises(ValueError, match="no reason"):
            take(**chose("first", reasons=reasons))
    with pytest.raises(ValueError, match="no choice for"):
        take(**chose("first", by_criterion=[]))


# Adding up


def answers(asks, said) -> dict[str, Choice]:
    """`said(viewer, first)` is what this viewer says when the film `first` comes first."""
    made = {}
    for ask in asks:
        chosen = said(ask.viewer, ask.first)
        made[ask.id] = Choice(ask.viewer, "x", dict.fromkeys((OVERALL, *NAMES), chosen), "", ())
    return made


def for_film(film: str):
    return lambda _, first: "first" if first == film else "second"


def test_only_the_same_answer_both_ways_round_counts() -> None:
    asks = compare.plan(["a", "b", "c"], 1, seed=1)
    assert sorted((a.viewer, a.first) for a in asks) == [(v, f) for v in "abc" for f in ("one", "two")]
    added = compare.add_up(asks, answers(asks, for_film("two")), NAMES)
    assert added["questions"][OVERALL] == {
        "winner": "two", "one": 0, "two": 3, "neither": 0, "unsettled": 0, "alike": 1.0,
    }  # fmt: skip
    assert added["same_both_ways"] == 1 and added["chose_the_first"] == 0.5

    habit = compare.add_up(asks, answers(asks, lambda *_: "first"), NAMES)
    assert habit["questions"][OVERALL]["unsettled"] == 3 and habit["questions"][OVERALL]["winner"] is None
    assert habit["same_both_ways"] == 0 and habit["chose_the_first"] == 1

    tie = compare.add_up(asks, answers(asks, lambda *_: "neither"), NAMES)
    assert tie["questions"][OVERALL]["neither"] == 3 and tie["questions"][OVERALL]["winner"] is None
    assert tie["same_both_ways"] == 1 and tie["chose_the_first"] is None


def test_half_of_the_votes_is_not_a_win_and_half_a_vote_does_not_count() -> None:
    asks = compare.plan(["a", "b"], 1, seed=1)
    split = answers(
        asks, lambda viewer, first: for_film("one")(viewer, first) if viewer == "a" else "neither"
    )
    assert compare.add_up(asks, split, NAMES)["questions"][OVERALL]["winner"] is None
    split.pop(next(ask.id for ask in asks if ask.viewer == "b"))
    added = compare.add_up(asks, split, NAMES)
    assert (added["votes"], added["asked_one_way_only"]) == (1, 1)
    assert added["questions"][OVERALL]["winner"] == "one"
    assert added["same_reader_both_ways"] == 1


def test_the_order_is_shuffled_and_can_be_had_again() -> None:
    plans = [tuple((a.viewer, a.first) for a in compare.plan(["a", "b", "c"], 2, seed)) for seed in range(6)]
    assert len(set(plans)) > 3
    assert compare.plan(["a"], 3, 5) == compare.plan(["a"], 3, 5)
    assert len({a.id for a in compare.plan(["a"], 50)}) == 100
    with pytest.raises(UsageError):
        compare.plan(["a"], 0)


def test_what_viewers_share_and_where_they_part() -> None:
    def view(name: str, at: float, feeling: str, score: float, swiped: float | None = None) -> View:
        read = view_of(
            {"seen_by": "x", "marks": [mark(at, feeling)], **ending(scores=scores(score=score))},
            name,
            [0.0, at],
            NAMES,
        )
        return dataclasses.replace(read, swiped_at=swiped)

    views = [view("a", 1.0, "laugh", 0.2, 1.0), view("b", 1.5, "smile", 0.8), view("c", 1.75, "bored", 0.5)]
    added = agreement.of_views(views, NAMES)
    assert added["swiped"] == 1 and added["swiped_at"] == [1.0] and added["would"] == {"like": 3}
    [moment] = added["moments"]
    assert moment["viewers"] == ["a", "b", "c"] and moment["agreed"] is False
    assert added["scores"]["hook"] == {"mean": 0.5, "lowest": 0.2, "highest": 0.8, "gap": 0.4, "given_by": 3}
    assert not added["bunched"]
    assert agreement.of_views([view("a", 1, "laugh", 0.7), view("b", 1, "laugh", 0.72)], NAMES)["bunched"]
    alone = agreement.of_views(views[:1], NAMES)
    assert alone["gap"] is None and alone["moments"] == []


# A model that we call


def film_brain(body: dict) -> dict:
    """Marks the first time that it is told, one that comes later, and swipes at the second sheet."""
    told, judged = part(ending(), "understood", "would"), part(ending(), "scores")
    turn = sum(m["role"] == "assistant" for m in body["messages"])
    match turn:
        case 0:
            return says("", call("go_on", marks=[mark(0.0), mark(3.0)]))  # 3.0 is on a later sheet
        case 1:
            return says("", call("tell", **told))  # too early
        case 2:
            return says(
                "", call("go_on", marks=[mark(1.5, "bored")], swiped_at=1.8, swiped_why="It only slides.")
            )
        case 3:
            return says("", call("go_on", marks=[]))
        case 4:
            return says("", call("hand_in", **judged))  # before it told anything
        case 5:
            return says("", call("tell", **told))
        case _:
            return says("", call("hand_in", **judged))


@needs_ffmpeg
def test_a_viewer_gets_the_film_piece_by_piece(tmp_path: Path, films, server) -> None:
    panel = viewers.panel(("scroller", "animator"))
    with server(film_brain, name="small-one") as model:
        made = critic.review(films[0], tmp_path, panel, model="openai:small-one")
    assert made["missing"] == [] and made["how"] == "model"
    assert [v["viewer"] for v in made["views"]] == ["scroller", "animator"]
    [first, _] = made["views"]
    assert [m["at"] for m in first["marks"]] == [0.0, 1.5] and first["dropped"] == 1
    assert (first["swiped_at"], first["seen_by"]) == (1.8, "small-one")
    opening = next(b for b in model.requests if len(b["messages"]) == 2)
    pictures = [p for p in opening["messages"][1]["content"] if p["type"] == "image_url"]
    assert len(pictures) == 1  # and not the rest of the film
    assert "secret-red" not in json.dumps(model.requests)
    said = json.dumps(model.requests)
    assert "not the time for it, so call `go_on`" in said and "so call `tell` first" in said
    # By what the film is judged is told last, or it would say what to look for.
    assert first["understood"] == "A square crosses."
    for body in model.requests:
        turns = sum(m["role"] == "assistant" for m in body["messages"])
        assert ("Stops the thumb" in json.dumps(body)) == (turns >= 6)
    assert json.loads((tmp_path / "review.json").read_text(encoding="utf-8")) == json.loads(json.dumps(made))
    assert "swiped at 1.80 s: It only slides." in critic.overview(made)


@needs_ffmpeg
def test_two_films_are_compared_blind(tmp_path: Path, films, server) -> None:
    """The script prefers the film with fewer pictures, wherever it stands."""

    def brain(body: dict) -> dict:
        text = body["messages"][1]["content"][0]["text"]
        first, second = re.search(r"The first (\d+) are the first film, the other (\d+)", text).groups()
        whole = chose("first" if int(first) < int(second) else "second")
        chosen = "Stops the thumb" in json.dumps(body)
        assert chosen == (sum(m["role"] == "assistant" for m in body["messages"]) == 1)
        if not chosen:
            return says("", call("choose", **part(whole, "overall", "why", "reasons")))
        return says("", call("hand_in", **part(whole, "by_criterion")))

    long = draw(tmp_path / "secret-long.mp4", "green", 9)
    with server(brain) as model:
        made = compare.prefer(
            (long, films[0]), tmp_path / "out", viewers.panel(), model="openai:small-one", seed=3
        )
    main = made["together"]["questions"][OVERALL]
    assert main["winner"] == "two" and main["two"] == 5
    assert made["together"]["same_reader_both_ways"] == 0
    assert {r["film"] for a in made["answers"] for r in a["reasons"]} == {"two"}
    assert len(model.requests) == 20  # the choice, and then the questions
    assert "readers" not in made["together"]
    assert "secret" not in json.dumps(model.requests)
    assert "secret-red.mp4: 5 of 5 votes" in compare.overview(made)


@needs_ffmpeg
def test_one_viewer_that_fails_does_not_spoil_the_others(tmp_path: Path, films, server) -> None:
    def brain(body: dict) -> dict:
        return says("I like films.") if "Animator" in json.dumps(body) else film_brain(body)

    with server(brain):
        made = critic.review(films[0], tmp_path, viewers.panel(("animator", "player")), model="openai:x")
        assert [v["viewer"] for v in made["views"]] == ["player"]
        assert made["missing"] == ["animator: the viewer did not finish: it did not use its tool"]
        with pytest.raises(PlayerError):
            critic.review(films[0], tmp_path, viewers.panel(("animator",)), model="openai:x")


# By hand


@needs_ffmpeg
def test_answers_written_by_hand_are_checked_like_a_models(tmp_path: Path, films, capsys) -> None:
    folder = tmp_path / "packet"
    flags = ["--viewer", "scroller", "--viewer", "player", "--by-hand", str(folder)]
    assert cli(["review", str(films[0]), *flags]) == 0
    ask = (folder / "scroller" / "ASK.md").read_text(encoding="utf-8")
    assert "Scroller" in ask and "secret-red" not in ask and (folder / "scroller" / "sheet-1.jpg").is_file()
    assert "hook" not in ask and "payoff" not in ask  # these wait in a file of their own
    assert "hook (Stops the thumb)" in (folder / "scroller" / "QUESTIONS.md").read_text(encoding="utf-8")
    assert cli(["review", "--read", str(folder)]) == 2
    good = {"seen_by": "a script", "marks": [mark(0.5), mark(77)], **ending()}
    (folder / "scroller" / "answer.json").write_text(json.dumps(good), encoding="utf-8")
    (folder / "player" / "answer.json").write_text(json.dumps(good | {"understood": ""}), encoding="utf-8")
    assert cli(["review", "--read", str(folder), "--example"]) == 1  # one answer is missing
    out = capsys.readouterr().out
    assert "THIS IS AN EXAMPLE" in out and "Missing: player: `understood` is empty" in out
    made = json.loads((folder / "review.json").read_text(encoding="utf-8"))
    assert made["example"] is True and made["views"][0]["dropped"] == 1
    (folder / "player" / "answer.json").write_text(json.dumps(good), encoding="utf-8")
    assert cli(["review", "--read", str(folder)]) == 0
    assert "so this is one opinion" in capsys.readouterr().out
    assert cli(["review", str(films[0]), *flags]) == 2  # never over answers that are there
    assert cli(["prefer", "--read", str(folder)]) == 2  # of the other kind


@needs_ffmpeg
def test_a_comparison_by_hand(tmp_path: Path, films, capsys) -> None:
    folder = tmp_path / "packet"
    assert (
        cli(["prefer", *map(str, films), "--viewer", "player", "--by-hand", str(folder), "--seed", "1"]) == 0
    )
    packet = json.loads((folder / "packet.json").read_text(encoding="utf-8"))
    for ask in packet["asks"]:
        own = folder / ask["id"]
        assert "secret" not in "".join(p.read_text(encoding="utf-8") for p in own.glob("*.md"))
        assert "payoff" not in (own / "ASK.md").read_text(encoding="utf-8")
        said = {"seen_by": "one session", **chose("first" if ask["first"] == "two" else "second")}
        (own / "answer.json").write_text(json.dumps(said), encoding="utf-8")
    assert cli(["prefer", "--read", str(folder)]) == 0
    out = capsys.readouterr().out
    assert "secret-blue.mp4: 1 of 1 votes, both ways round." in out
    assert "1 votes had one session for both ways round" in out


@needs_ffmpeg
def test_nothing_is_spent_without_a_yes(films, capsys, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", None)
    assert cli(["prefer", *map(str, films), "--estimate"]) == 0
    assert "Estimated cost: $" in capsys.readouterr().out
    assert cli(["prefer", *map(str, films)]) == 2
    assert cli(["review", str(films[0]), "--max-cost", "0.001", "--yes"]) == 2
    assert cli(["review"]) == 2 and cli(["prefer", str(films[0])]) == 2
    assert list(tmp_path.iterdir()) == []


# Who watches, and by what


def test_viewers_and_criteria_of_your_own(tmp_path: Path) -> None:
    assert len(viewers.panel()) == 5
    own = tmp_path / "grandma.md"
    own.write_text("# Grandma: likes cats\n\nYou like cats.", encoding="utf-8")
    assert viewers.find(str(own)).text == "You like cats."
    with pytest.raises(UsageError, match="animator"):
        viewers.find("nobody")
    with pytest.raises(UsageError, match="two viewers"):
        viewers.panel(("player", "player"))
    file = tmp_path / "criteria.toml"
    file.write_text('ours = true\n[[criterion]]\nname = "cosy"\nlook_for = "High: warm."\n', encoding="utf-8")
    rubric = load_rubric(file, FILM_RUBRIC)
    assert rubric.names == [*NAMES, "cosy"]
    panel = viewers.panel()
    assert critic.fingerprint(rubric, panel) != critic.fingerprint(FILM_RUBRIC, panel)
    assert asking.rubric_from(json.loads(json.dumps(dataclasses.asdict(rubric)))) == rubric


def test_the_first_seconds_are_looked_at_most() -> None:
    times = asking.times_of(10)
    assert sum(t < 2 for t in times) == 8 and times[-1] == 10 and times == sorted(times)
    assert len(asking.times_of(600)) <= asking.MOST_PICTURES + 1
    assert asking.times_of(0.4)[-1] == 0.4


# Against real numbers


def verdict(folder: Path, name: str, winner: str | None, **more) -> None:
    films = {
        n: {"name": f"{name}-{n}.mp4", "sha256": f"{name}{n}".encode().hex().ljust(64, "0")}
        for n in ("one", "two")
    }
    made = {
        "schema": "playtester-film-preference/1", "films": films, "fingerprint": "f", "how": "model",
        "together": {"questions": {OVERALL: {"winner": winner}}}, **more,
    }  # fmt: skip
    (folder / name).mkdir()
    (folder / name / "preference.json").write_text(json.dumps(made), encoding="utf-8")


def test_verdicts_are_held_against_what_happened(tmp_path: Path, capsys) -> None:
    rows = ["film,likes_per_view,views"]
    for n, winner in enumerate(("one", "one", "two", None, "one")):
        verdict(tmp_path, f"p{n}", winner)
        rows += [f"p{n}-one.mp4,0.{n + 2},", f"p{n}-two.mp4,0.1,7"]  # the first is always the better one
    verdict(tmp_path, "unknown", "one")
    verdict(tmp_path, "made-up", "one", example=True)
    verdict(tmp_path, "itself", "one", same_film=True)
    csv = tmp_path / "results.csv"
    csv.write_text("\n".join(rows), encoding="utf-8")
    out = tmp_path / "found.json"
    flags = ["--results", str(csv), "--measure", "likes_per_view", "--out", str(out)]
    assert cli(["reality", str(tmp_path), *flags]) == 0
    found = json.loads(out.read_text(encoding="utf-8"))
    assert found["pairs"][OVERALL] == {"right": 3, "of": 4, "no_winner": 1, "chance": 0.625, "enough": False}
    assert (found["without_results"], found["examples_left_out"], found["same_film_left_out"]) == (1, 1, 1)
    assert "TOO FEW" in capsys.readouterr().out
    assert cli(["reality", str(tmp_path), "--results", str(csv), "--measure", "love"]) == 2


def test_the_sums_behind_it() -> None:
    assert reality.by_chance(9, 10) == pytest.approx(22 / 1024)
    assert reality.by_chance(5, 10) == 1
    assert reality.rank_agreement([1, 2, 3], [10, 20, 90]) == 1
    assert reality.rank_agreement([1, 2, 3], [3, 2, 1]) == -1
    assert reality.rank_agreement([1, 1, 1], [3, 2, 1]) is None


@pytest.mark.parametrize("text", ["name,x\na,1", "film,x\na,1\na,2", "film,x\na,many", "film,x\na,nan", ""])
def test_results_that_cannot_be_right_are_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / "r.csv").write_text(text, encoding="utf-8")
    with pytest.raises(UsageError):
        reality.load_results(tmp_path / "r.csv")


def test_a_real_film_is_found_by_its_sha() -> None:
    film = {"name": "a.mp4", "sha256": "abcdef0123456789"}
    assert reality._real(film, {"abcdef01": {"x": 3}, "a.mp4": {"x": 1}}, "x") == 3
    assert reality._real(film, {"abc": {"x": 3}, "a.mp4": {"x": 1}}, "x") == 1
