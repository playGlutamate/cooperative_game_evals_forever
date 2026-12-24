"""Who plays: sessions and their limits, players without a model, and a model on a stand-in server."""

import asyncio
import io
import json
import random
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

import playtester
from playtester.agents import loop, personas
from playtester.agents.confirm import Confirmer
from playtester.agents.interface import PlayerError, UsageError
from playtester.agents.pictures import alike, prepare
from playtester.agents.prices import CLAUDE, estimate, own_price, parse_price
from playtester.agents.record import Recorder
from playtester.agents.run import Plan, play
from playtester.agents.scripted import invent, lines_of, parse_moves
from playtester.agents.session import AGAIN, FINISH, LOOK, NOTE, OTHER, Limits, Session
from playtester.cli import run as command_line
from playtester.commands.run import KINDS
from playtester.errors import PlaytesterError
from playtester.examples.lantern import Lantern
from playtester.games import open_game
from playtester.settings import read_settings
from tests.playtester.fake_model import FakeModel, call, one_after_the_other, says, turn

REPO = Path(__file__).parents[2]
CRASHY = """
import os
from playtester.examples.lantern import Lantern, serve

class Crashy(Lantern):
    name = "Crashy"
    actions = (*Lantern.actions, {"name": "sing", "description": "Sing"})
    songs = 0

    def reset(self, seed=0):
        self.songs = 0
        super().reset(seed)

    def act(self, name, arguments):
        if name != "sing":
            return super().act(name, arguments)
        self.news = []
        self.songs += 1
        if self.songs == 3:
            print("fault in ear.cpp:42", flush=True)
            os._exit(3)

serve(Crashy())
"""
REVIEW = {"ending": "gave_up", "summary": "Dark.", "fun": "The dark.", "confusing": "The dark."}
LAST = {**REVIEW, "enjoyment": 0.5, "confusion": 0.25}


def lantern():
    return open_game(Lantern)


def session(folder: Path, open_it=lantern, persona: str = "first-timer", **more) -> Session:
    recorder = Recorder(folder)
    (folder / "frames").mkdir(exist_ok=True)
    more.setdefault("limits", Limits())
    made = Session(open_it, recorder, "1-test", personas.find(persona), seed=5, **more)
    made.start()
    return made


def crashy(folder: Path):
    (folder / "crashy.py").write_text(CRASHY, encoding="utf-8")
    text = f'[game]\ncommand = "python3 crashy.py"\nenv = {{ PYTHONPATH = {json.dumps(str(REPO))} }}\n'
    (folder / "playtester.toml").write_text(text, encoding="utf-8")
    settings = read_settings(text, folder / "playtester.toml")
    return lambda: open_game(settings)


def kinds(folder: Path) -> list[str]:
    return [line["type"] for line in lines_of(folder)]


# What a player may know


def test_a_player_never_sees_the_hidden_state_but_the_record_holds_it(tmp_path: Path) -> None:
    s = session(tmp_path)
    shown = [s.prompt, s.last.text, *(s.call("move", {"direction": d}).text for d in ("up", "down", "left"))]
    assert not any('"door"' in text or "'door'" in text for text in shown)
    steps = [line for line in lines_of(tmp_path) if line["type"] == "step"]
    assert all("door" in step["state"] for step in steps if step["ok"])


def test_a_player_knows_what_is_owed_to_the_playtest(tmp_path: Path) -> None:
    alone = session(tmp_path)
    assert "The game waits for you" in alone.prompt and "Others play" not in alone.prompt
    assert "Others play in the same game" in session(tmp_path, shared=True).prompt


def test_the_maker_can_choose_to_show_the_state(tmp_path: Path) -> None:
    assert '"door"' in session(tmp_path, show_state=True).last.text


def test_problems_of_the_engine_are_recorded_and_not_shown(tmp_path: Path) -> None:
    class Broken(Lantern):
        def act(self, name, arguments):
            raise ValueError("null reference in Hero.cs")

    s = session(tmp_path, lambda: open_game(Broken))
    assert "Hero.cs" not in s.call("listen", {}).text
    assert any("Hero.cs" in str(line.get("problems")) for line in lines_of(tmp_path))


# Limits


def test_actions_end_at_the_limit_and_the_review_is_still_possible(tmp_path: Path) -> None:
    s = session(tmp_path, limits=Limits(actions=2))
    for _ in range(2):
        s.call("listen", {})
    refused = s.call("listen", {})
    assert refused.is_error and FINISH in refused.text and s.actions == 2
    assert not s.call(NOTE, {"kind": "fun", "about": "x", "text": "y"}).is_error
    s.call(FINISH, LAST)
    assert s.over == "finished" and s.call(LOOK, {}).is_error


def test_looking_costs_no_action(tmp_path: Path) -> None:
    s = session(tmp_path)
    s.call(LOOK, {})
    assert s.actions == 0


def test_time_ends_a_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s = session(tmp_path, limits=Limits(minutes=0.001))
    time.sleep(0.1)
    assert "minutes are over" in s.call("listen", {}).text
    monkeypatch.setattr("playtester.agents.session.GRACE_SEC", 0.0)
    assert s.call(NOTE, {"kind": "fun", "about": "x", "text": "y"}).is_error and s.over == "out of time"


def test_money_leaves_room_for_the_review(tmp_path: Path) -> None:
    s = session(tmp_path, limits=Limits(cost=1.0))
    s.spend(cost=0.79)
    assert not s.closing
    s.spend(cost=0.02)
    assert s.closing and not s.over


@pytest.mark.parametrize(
    ("tool", "arguments", "says_so"),
    [
        ("fly", {}, "there is no tool"),
        ("move", {}, "`direction` is missing"),
        ("move", {"direction": 3}, "must be of type string"),
        ("move", {"direction": "sideways"}, "must be one of"),
        ("move", ["up"], "must be an object"),
        (NOTE, {"kind": "praise", "about": "a", "text": "b"}, "must be one of"),
    ],
)
def test_a_wrong_call_is_explained_and_costs_nothing(tmp_path: Path, tool, arguments, says_so) -> None:
    s = session(tmp_path)
    reply = s.call(tool, arguments)
    assert reply.is_error and says_so in reply.text and s.actions == 0


def test_a_players_strange_words_do_not_break_the_record(tmp_path: Path) -> None:
    s = session(tmp_path)
    s.call(NOTE, {"kind": "fun", "about": "\ud800", "text": "a\nb\u2028c"})
    s.call("listen", {"x": float("nan")})
    assert kinds(tmp_path).count("note") == 1


def test_a_player_is_asked_how_it_feels_at_no_cost(tmp_path: Path) -> None:
    s = session(tmp_path, feelings=("enjoyment", "confusion", "tension"), feelings_every=2)
    good = {"enjoyment": 0.7, "confusion": 0.2, "tension": 1, "note": "Dark!"}
    assert "`feel` now" in s.prompt and "tension" in s.prompt
    assert not s.call("feel", good).is_error and s.actions == 0
    assert "How does it feel" not in s.call("listen", {}).text
    assert "How does it feel" in s.call("listen", {}).text
    wrong = s.call("feel", {**good, "enjoyment": 7})
    assert wrong.is_error and "from 0 to 1" in wrong.text
    # It was asked, plays on, and is asked anew: the first question stays without an answer.
    s.call("listen", {})
    assert "How does it feel" in s.call("listen", {}).text
    s.call(FINISH, {**LAST, "tension": 0})
    lines = list(lines_of(tmp_path))
    assert [(x["why"], x["values"]["enjoyment"]) for x in lines if x["type"] == "feel"] == [
        ("start", 0.7),
        ("end", 0.5),
    ]
    assert [x["type"] for x in lines if x["type"].startswith("feel_")] == ["feel_wrong", "feel_missed"]


def test_losing_is_a_moment_to_ask(tmp_path: Path) -> None:
    s = session(tmp_path, feelings_every=99)
    s.call("feel", {"enjoyment": 0.5, "confusion": 0.5})
    last = [s.call("listen", {}).text for _ in range(10)][-1]
    assert "YOU LOST" in last and "How does it feel" in last


def test_seats_of_one_game_have_a_session_each(tmp_path: Path) -> None:
    """The shared game itself is somebody else's part: here every seat just has a lantern."""

    def seats(count: int):
        games = [open_game(Lantern) for _ in range(count)]
        for game, name in zip(games, ("red", "blue"), strict=True):
            game.seat = name
        return games

    plan = Plan("", agents=("random", "random"), mode="co-op", max_actions=5, seed=1, root=tmp_path)
    report = play(plan, lantern, say=lambda _: None, open_seats=seats)
    assert [p["id"] for p in report.data["players"]] == ["red", "blue"]
    assert report.data["mode"] == "co-op" and report.feelings == []
    assert "neither a win nor a loss in 10 actions" in report.headline
    with pytest.raises(UsageError, match="3 seats and 2"):
        Plan("", agents=("random",) * 3, players=("breaker", "impatient")).lineup()


def test_a_wall_is_no_error_of_the_tool(tmp_path: Path) -> None:
    s = session(tmp_path)
    replies = [s.call("move", {"direction": d}) for d in ("up", "left") * 4]
    walls = [r for r in replies if "rock in the way" in r.text]
    assert walls and all(r.refused and not r.is_error for r in walls)


def test_a_review_in_one_heap_is_sorted_into_its_fields(tmp_path: Path) -> None:
    """Claude Haiku 5.5 wrote one like this."""
    s = session(tmp_path)
    heap = (
        'It is <b>dark</b>.</confusing> <parameter name="goal">The key.</goal> <rules>Seen: oil < 9.</rules> '
        "<play_again>3</play_again> <answer>Yes.</answer>"
    )
    assert not s.call(FINISH, {**LAST, "confusing": heap}).is_error
    assert s.review == {
        **REVIEW, "confusing": "It is <b>dark</b>.", "goal": "The key.", "rules": "Seen: oil < 9.",
        "play_again": 3, "answer": "Yes.",
    }  # fmt: skip


# Games that change or fail


def test_an_action_that_appears_later_can_be_done(tmp_path: Path) -> None:
    class Later(Lantern):
        @property
        def actions(self):
            dance = {"name": "dance", "description": "Dance"}
            return (Lantern.actions[0], dance) if getattr(self, "oil", 30) < 30 else Lantern.actions

        def observe(self):
            return {**super().observe(), "actions": list(self.actions)}

        def act(self, name, arguments):
            if name == "dance":
                self.news = ["You dance."]
            else:
                super().act(name, arguments)

    s = session(tmp_path, lambda: open_game(Later))
    told = s.call("listen", {}).text
    assert "Possible now: move, dance" in told and "dance: Dance" in told
    assert "You dance." in s.call("do_new_action", {"name": "dance"}).text


def test_an_action_with_the_name_of_our_own_tool_keeps_working(tmp_path: Path) -> None:
    class Same(Lantern):
        actions = (*Lantern.actions, {"name": AGAIN, "description": "Their own"})

        def act(self, name, arguments):
            self.news = [f"did {name}"]

    s = session(tmp_path, lambda: open_game(Same))
    assert f"did {AGAIN}" in s.call(f"{AGAIN}_in_game", {}).text


def test_a_crash_is_written_down_and_the_player_goes_on(tmp_path: Path) -> None:
    s = session(tmp_path, crashy(tmp_path))
    try:
        s.call("listen", {})
        for _ in range(2):
            s.call("sing", {})
        assert "crashed" in s.call("sing", {}).text
        assert s.call("listen", {}).text and not s.over
    finally:
        s.close()
    crash = next(line for line in lines_of(tmp_path) if line["type"] == "crash")
    assert crash["exit_code"] == 3 and "ear.cpp" in crash["log"] and len(crash["steps"]) == 4

    found = Confirmer(crashy(tmp_path), 5).check(s.failures[0])
    assert (found.happened, found.tries, found.shortened) == (2, 2, True)
    assert [step["name"] for step in found.steps] == ["sing"] * 3


# Pictures


def test_a_large_picture_is_made_smaller_and_clicks_are_translated(tmp_path: Path) -> None:
    out = io.BytesIO()
    Image.new("RGB", (2560, 1280), "red").save(out, "PNG")
    clicked = []

    class Big(Lantern):
        actions = (
            {
                "name": "click",
                "arguments": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "integer", "format": "screen-x"},
                        "y": {"type": "integer", "format": "screen-y"},
                    },
                },
            },
        )

        def act(self, name, arguments):
            clicked.append(arguments)

        def screenshot(self):
            return out.getvalue()

    s = session(tmp_path, lambda: open_game(Big))
    assert s.size == (1280, 640)
    s.call("click", {"x": 100, "y": 50})
    assert clicked == [{"x": 200, "y": 100}]


def test_colour_blind_players_cannot_tell_red_from_green() -> None:
    def seen(colour, blindness):
        out = io.BytesIO()
        Image.new("RGB", (8, 8), colour).save(out, "PNG")
        found = prepare(out.getvalue(), blindness=blindness)
        return Image.open(io.BytesIO(found.picture.data)).convert("RGB").getpixel((0, 0))

    def apart(a, b):
        return sum(abs(x - y) for x, y in zip(a, b, strict=True))

    red, green = (200, 60, 40), (110, 120, 40)
    assert apart(seen(red, "deuteranopia"), seen(green, "deuteranopia")) < apart(red, green) / 2
    assert seen((128, 128, 128), "deuteranopia") == pytest.approx((128, 128, 128), abs=3)


def test_what_is_no_picture_is_left_out() -> None:
    assert prepare(b"not a picture") is None


def test_a_small_hero_that_moved_is_a_new_picture() -> None:
    def thumb(x: int) -> bytes:
        image = Image.new("RGB", (800, 450), "skyblue")
        image.paste("red", (x, 300, x + 24, 324))
        out = io.BytesIO()
        image.save(out, "JPEG", quality=70)
        return prepare(out.getvalue()).thumb

    assert alike(thumb(100), thumb(100)) and not alike(thumb(100), thumb(130))
    assert alike(b"\x05" * 1024, b"\x08" * 1024)


# Kinds of player


def test_every_kind_of_player_can_be_read() -> None:
    assert list(KINDS) == personas.names()
    for name in personas.names():
        found = personas.find(name)
        assert ": " in found.title and len(found.text) > 100 and "<!--" not in found.text
    assert personas.find("colorblind").blindness == "deuteranopia"


def test_the_maker_can_bring_a_player(tmp_path: Path) -> None:
    (tmp_path / "grandma.txt").write_text("You are 80 and have played cards all your life.", encoding="utf-8")
    assert "cards" in personas.find("grandma.txt", tmp_path).text
    with pytest.raises(UsageError, match="breaker"):
        personas.find("braker")


# Players without a model


def test_the_same_seed_plays_the_same_way(tmp_path: Path) -> None:
    def moves(name: str):
        plan = Plan("random", max_actions=40, seed=3, out=Path(name), root=tmp_path)
        play(plan, lantern, say=lambda _: None)
        return [(x["action"], x["arguments"]) for x in lines_of(tmp_path / name) if x["type"] == "step"]

    assert moves("a") == moves("b")


def test_what_dice_invent_fits_the_schema() -> None:
    dice = random.Random(1)
    schema = {
        "type": "object",
        "required": ["n", "s", "keys", "x"],
        "properties": {
            "n": {"type": "integer", "minimum": 3, "maximum": 5},
            "s": {"enum": ["a", "b"]},
            "keys": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
            "x": {"type": "integer", "format": "screen-x"},
        },
    }
    for rude in (False, True) * 50:
        made = invent(schema, dice, (64, 48), rude=rude)
        assert (
            3 <= made["n"] <= 5 and made["s"] in "ab" and 1 <= len(made["keys"]) <= 2 and 0 <= made["x"] < 64
        )


def test_dice_do_not_wait_for_long() -> None:
    dice = random.Random(1)
    place = {"type": "integer", "format": "screen-x"}
    rules = {"seconds": {"type": "number", "maximum": 30}, "x": place, "y": {**place, "format": "screen-y"}}
    made = [invent({"type": "object", "properties": rules}, dice, (64, 48)) for _ in range(200)]
    waits = [m["seconds"] for m in made if "seconds" in m]
    assert waits and 0.1 <= min(waits) and max(waits) <= 2
    assert all({"x", "y"} <= set(m) for m in made)


def test_a_missing_adapter_is_said_at_once(tmp_path: Path) -> None:
    (tmp_path / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="G"\n', encoding="utf-8"
    )
    (tmp_path / "playtester.toml").write_text('[game]\nengine = "godot"\n', encoding="utf-8")
    with pytest.raises(PlaytesterError, match="not in place") as error:
        playtester.run(agent="random", game=tmp_path)
    assert error.value.fix == "playtester init"


def test_moves_can_be_written_by_hand() -> None:
    text = '# a comment\nmove direction=up\nwait seconds=0.5\n{"name": "listen"}\n'
    assert parse_moves(text, "x") == [
        ("move", {"direction": "up"}),
        ("wait", {"seconds": 0.5}),
        ("listen", {}),
    ]
    with pytest.raises(UsageError, match="line 1"):
        parse_moves("move up", "x")


def test_an_earlier_run_can_be_repeated(tmp_path: Path) -> None:
    first = play(Plan("random", max_actions=30, seed=3, root=tmp_path), lantern, say=lambda _: None)
    second = play(Plan("replay:last", max_actions=99, seed=3, root=tmp_path), lantern, say=lambda _: None)
    assert first.status == second.status and first.actions == second.actions == 30


# Whole runs


def test_a_crash_is_a_finding_and_can_be_repeated(tmp_path: Path) -> None:
    plan = Plan("random", max_actions=60, seed=1, root=tmp_path)
    report = play(plan, crashy(tmp_path), say=lambda _: None)
    assert report.crashed and "crash" in report.headline
    crash = next(f for f in report.findings if f["kind"] == "crash")
    assert crash["again"]["happened"] == 2
    script = report.path / crash["again"]["file"]
    again = play(Plan(f"script:{script}", seed=1, root=tmp_path), crashy(tmp_path), say=lambda _: None)
    assert again.crashed


def test_run_from_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = playtester.run(agent="random", game=Lantern, max_actions=20, out="here")
    assert (report.crashed, report.actions, report.path) == (False, 20, Path("here"))
    assert (tmp_path / "here" / "report.html").exists()
    with pytest.raises(UsageError, match="a game each"):
        playtester.run(agent="random", game=Lantern(), players=["breaker", "impatient"])


def test_a_folder_that_is_not_ours_is_never_emptied(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "novel.txt").write_text("mine", encoding="utf-8")
    with pytest.raises(UsageError, match="not empty"):
        play(Plan("random", out=Path("docs"), root=tmp_path), lantern, say=lambda _: None)
    assert (tmp_path / "docs" / "novel.txt").read_text(encoding="utf-8") == "mine"


def test_a_name_that_nobody_has_says_who_can_play(tmp_path: Path) -> None:
    for name in ("", "gpt-5"):
        with pytest.raises(UsageError, match="random"):
            play(Plan(name, root=tmp_path), lantern, say=lambda _: None)


# A model


@pytest.fixture
def models_plan(tmp_path: Path):
    def make(**more) -> Plan:
        return Plan("openai:small-one", root=tmp_path, seed=5, **more)

    return make


def serve(monkeypatch: pytest.MonkeyPatch, model: FakeModel) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", model.url)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")


GOOD = (
    says("I look around.", call("move", direction="left"), call("listen")),
    says("", call(NOTE, kind="fun", about="the dark", text="I like it.")),
    says("", call(FINISH, **LAST, answer="Yes")),
)


def test_a_model_plays_and_its_words_are_kept_apart_from_facts(tmp_path, monkeypatch, models_plan) -> None:
    with FakeModel(one_after_the_other(*GOOD)) as model:
        serve(monkeypatch, model)
        report = play(models_plan(ask="Was it dark?"), lantern, say=lambda _: None)
    assert [(f["kind"], f["basis"]) for f in report.findings] == [("fun", "said")]
    assert report.data["answers"] == [{"player": "1-first-timer", "text": "Yes"}]
    assert "Was it dark?" in str(model.requests[0]["messages"]) and "image_url" in str(model.requests[0])
    assert not any("sk-secret" in p.read_text(encoding="utf-8") for p in report.path.glob("*.*"))


def test_several_players_agree(monkeypatch, models_plan) -> None:
    with FakeModel(one_after_the_other(*GOOD)) as model:
        serve(monkeypatch, model)
        report = play(models_plan(players=("first-timer", "impatient")), lantern, say=lambda _: None)
    assert report.findings[0]["players"] == ["1-first-timer", "2-impatient"]


def test_a_model_that_stops_talking_is_reminded_then_let_go(monkeypatch, models_plan) -> None:
    with FakeModel(one_after_the_other(says("", call("listen")), says("I am done."))) as model:
        serve(monkeypatch, model)
        report = play(models_plan(), lantern, say=lambda _: None)
    assert len(model.requests) == 4
    assert report.data["players"][0]["ended"] == "stopped without a review"
    assert report.data["players"][0]["problem"] is None


def test_a_model_that_only_writes_has_made_no_playtest(monkeypatch, tmp_path, capsys) -> None:
    """As small models do on a server without tool calls. In CI this must not look like a good playtest."""
    settings = tmp_path / "playtester.toml"
    settings.write_text('[game]\npython = "playtester.examples.lantern:Lantern"\n')
    with FakeModel(lambda body: says('{"name": "move", "arguments": {"direction": "up"}}')) as model:
        serve(monkeypatch, model)
        code = command_line(
            [
                "run",
                "--agent",
                "openai:small",
                "--yes",
                "--out",
                str(tmp_path / "r"),
                "--settings",
                str(settings),
            ]
        )
    assert code == 2
    assert len(model.requests) == 3  # reminded twice, like any other
    printed = capsys.readouterr()
    for text in (printed.out, printed.err, (tmp_path / "r" / "report.md").read_text(encoding="utf-8")):
        assert "used no tool at all" in text
        assert "may not support tool calls" in text
        assert "No crash" not in text
    data = json.loads((tmp_path / "r" / "report.json").read_text(encoding="utf-8"))
    assert data["headline"].startswith("There was no playtest: the model used no tool at all")
    assert data["players"][0]["ended"] == "the model used no tool at all"
    assert "report.html" in printed.out


def test_one_silent_model_does_not_hide_what_another_played(monkeypatch, models_plan) -> None:
    impatient = json.dumps(personas.find("impatient").text)[1:-1]

    def brain(body):
        silent = impatient in json.dumps(body["messages"])
        return says("Up!") if silent else GOOD[min(turn(body), 2)]

    with FakeModel(brain) as model:
        serve(monkeypatch, model)
        report = play(models_plan(players=("first-timer", "impatient")), lantern, say=lambda _: None)
    problems = [p["problem"] for p in report.data["players"]]
    assert problems[0] is None
    assert "used no tool at all" in problems[1]
    assert "There was no playtest" not in report.headline


def test_ctrl_c_during_a_models_turn_ends_soon_and_keeps_what_was_used(monkeypatch, tmp_path) -> None:
    asked, answer = threading.Event(), threading.Event()

    def brain(body):
        if not turn(body):
            return says("", call("listen"))
        asked.set()
        answer.wait(30)
        return says("too late")

    wait = time.sleep

    def interrupted(seconds: float) -> None:
        if threading.current_thread() is threading.main_thread() and asked.is_set():
            raise KeyboardInterrupt
        wait(seconds)

    monkeypatch.setattr("playtester.agents.run.time.sleep", interrupted)
    settings = tmp_path / "playtester.toml"
    settings.write_text('[game]\npython = "playtester.examples.lantern:Lantern"\n')
    out = tmp_path / "r"
    with FakeModel(brain) as model:
        serve(monkeypatch, model)
        code = command_line(
            ["run", "--agent", "openai:small", "--yes", "--out", str(out), "--settings", str(settings)]
        )
        answer.set()
    assert code == 130
    assert "was stopped before its end" in (out / "report.md").read_text(encoding="utf-8")
    data = json.loads((out / "report.json").read_text(encoding="utf-8"))
    player = data["players"][0]
    assert not data["complete"]
    assert player["ended"] == "stopped by the person who started it"
    assert (player["input_tokens"], player["output_tokens"]) == (100, 20)
    assert player["actions"] == 1


def test_malformed_calls_go_back_to_the_model(monkeypatch, models_plan) -> None:
    broken = {"type": "function", "function": {"name": "move", "arguments": "{direction: up"}}
    with FakeModel(one_after_the_other(says("", broken), GOOD[2])) as model:
        serve(monkeypatch, model)
        play(models_plan(), lantern, say=lambda _: None)
    assert "not valid JSON" in str(model.requests[1]["messages"])


def test_a_model_without_eyes_plays_on_with_text(monkeypatch, models_plan) -> None:
    def brain(body):
        if "image_url" in json.dumps(body):
            return 400, "this model does not support image input"
        return GOOD[min(turn(body), 2)]

    with FakeModel(brain) as model:
        serve(monkeypatch, model)
        report = play(models_plan(), lantern, say=lambda _: None)
    assert report.data["players"][0]["ended"] == "finished"


def test_no_request_is_sent_that_the_money_does_not_cover(monkeypatch, models_plan) -> None:
    with FakeModel(lambda body: says("", call("listen")), tokens=(20_000, 100)) as model:
        serve(monkeypatch, model)
        plan = models_plan(price=own_price([10, 10]), max_cost=0.5)
        report = play(plan, lantern, say=lambda _: None, agree=lambda offer: True)
    assert 0 < report.data["cost"] <= 0.5
    assert len(model.requests) <= 3


def test_nothing_is_asked_of_a_model_before_the_person_agrees(monkeypatch, models_plan, tmp_path) -> None:
    offers = []
    with FakeModel(one_after_the_other(*GOOD)) as model:
        serve(monkeypatch, model)
        plan = models_plan(price=own_price([1, 5]), max_cost=0.25)
        with pytest.raises(UsageError, match="nothing was spent"):
            play(plan, lantern, say=lambda _: None, agree=offers.append)
    assert model.requests == [] and not (tmp_path / ".playtester").exists()
    assert "60 actions" in offers[0] and "$0.25" in offers[0]


def test_an_unknown_price_must_be_told(monkeypatch, models_plan) -> None:
    monkeypatch.setenv("OPENAI_BASE_URL", "https://models.example.com/v1")
    with pytest.raises(UsageError, match="costs") as error:
        play(models_plan(), lantern, say=lambda _: None)
    assert "--price" in error.value.fix


def test_a_wrong_model_name_is_nobodys_playtest(monkeypatch, models_plan) -> None:
    with FakeModel(lambda body: (404, "no such model")) as model:
        serve(monkeypatch, model)
        plan = models_plan()
        plan.agent = "openai:other"
        with pytest.raises(PlayerError, match="404") as error:
            play(plan, lantern, say=lambda _: None)
    assert "small-one" in error.value.fix


def test_prices_and_estimates(tmp_path: Path) -> None:
    assert parse_price("free").free and parse_price("2.50/10").output == 10
    with pytest.raises(UsageError):
        parse_price("cheap")
    guess = estimate(session(tmp_path), CLAUDE["claude-haiku-5-5"])
    assert 0 < guess.low < guess.high < 1


def test_claude_gets_the_game_and_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """With a stand-in for the SDK: no model is asked."""
    sdk = pytest.importorskip("claude_agent_sdk")
    from playtester.agents.claude import ClaudePlayer

    seen = {"prompts": []}

    async def query(*, prompt, options):
        seen["options"] = options
        usage = {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0}
        blocks = [sdk.TextBlock(text="Hm.")]
        async for message in prompt:
            seen["prompts"].append(message["message"]["content"])
            for _ in range(2):  # one turn can come in two parts
                yield sdk.AssistantMessage(content=blocks, model="m", usage=usage, message_id="m1")
            if len(seen["prompts"]) == 2:
                await asyncio.to_thread(s.call, FINISH, LAST)
            yield sdk.ResultMessage(
                subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1,
                usage={"output_tokens": 300}, session_id="s", total_cost_usd=0.01 * len(seen["prompts"]),
            )  # fmt: skip

    monkeypatch.setattr(sdk, "query", query)
    s = session(tmp_path, limits=Limits(cost=0.5))
    ClaudePlayer("claude-haiku-5-5").play(s)
    options = seen["options"]
    assert options.tools == [] and options.setting_sources == [] and options.max_budget_usd == 0.5
    assert all(name.startswith("mcp__game__") for name in options.allowed_tools)
    assert "mcp__game__move" in options.allowed_tools
    assert seen["prompts"][0] == s.prompt and "review" in seen["prompts"][1]
    assert len(seen["prompts"]) == 2 and s.review is not None
    assert s.spent.cost == pytest.approx(0.02) and s.spent.turns == 1
    assert s.spent.output_tokens == 600


def test_claude_gets_the_pictures_of_a_request(monkeypatch: pytest.MonkeyPatch) -> None:
    sdk = pytest.importorskip("claude_agent_sdk")
    from playtester.agents.claude import converse

    told = []

    async def query(*, prompt, options):
        async for message in prompt:
            told.append(message["message"]["content"])
            yield sdk.ResultMessage(
                subtype="success",
                duration_ms=1,
                duration_api_ms=1,
                is_error=False,
                num_turns=1,
                session_id="s",
            )

    monkeypatch.setattr(sdk, "query", query)
    asyncio.run(converse(loop.Request("m", "s", "Look.", (), pictures=[loop.Image("QUJD")]), loop.Partner()))
    source = {"type": "base64", "media_type": "image/png", "data": "QUJD"}
    assert told == [[{"type": "text", "text": "Look."}, {"type": "image", "source": source}]]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot start a script in place of a program")
def test_claude_is_reminded_of_its_review_in_the_same_talk(tmp_path: Path, monkeypatch) -> None:
    """The real SDK, with a program of ours in place of Claude Code. It hands in its review when reminded."""
    transport = pytest.importorskip("claude_agent_sdk._internal.transport.subprocess_cli")
    from playtester.agents.claude import ClaudePlayer
    from tests.test_what_an_eval_sends import PROGRAM

    calls = f'([("listen", {{}})] if turn == 1 else [("{FINISH}", {LAST!r})])'
    source = PROGRAM.replace('[("act", {"steps": 2}), ("look", {})]', calls).replace('"task"', '"game"')
    source = source.replace("mcp__task__", "mcp__game__")
    log, program = tmp_path / "log", tmp_path / "claude"
    program.write_text(source % (sys.executable, str(log)), encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setattr(transport.SubprocessCLITransport, "_find_cli", lambda self: str(program))
    s = session(tmp_path)
    prompt = s.prompt
    ClaudePlayer("claude-haiku-5-5").play(s)
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    told = [m["message"]["content"] for kind, m in lines if kind == "stdin" and m["type"] == "user"]
    assert len(told) == 2 and told[0] == prompt and FINISH in told[1]
    assert s.actions == 1 and s.review is not None and s.over == "finished"
    assert s.spent.cost == pytest.approx(0.5)


# MCP


def test_an_outside_agent_plays_over_mcp(tmp_path: Path) -> None:
    """The real server as a process of its own, with the MCP package's own client."""
    pytest.importorskip("mcp")
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    crashy(tmp_path)
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "playtester", "mcp", "--max-actions", "20"],
        cwd=tmp_path,
        env={"PYTHONPATH": str(REPO)},
    )

    async def talk() -> list:
        async with stdio_client(server) as (read, write), ClientSession(read, write) as client:
            await client.initialize()
            replies = [await client.call_tool("act", {"actions": [{"name": "sing"}]})]
            replies.append(
                await client.call_tool("start_playtest", {"player": "breaker", "question": "Loud?"})
            )
            replies.append(
                await client.call_tool("act", {"actions": [{"name": "listen"}] + [{"name": "sing"}] * 5})
            )
            replies.append(await client.call_tool(FINISH, {**LAST, "answer": "Very"}))
            return replies

    early, start, act, end = asyncio.run(asyncio.wait_for(talk(), 60))
    assert early.is_error and "start_playtest" in early.content[0].text
    assert "Loud?" in start.content[0].text and start.content[1].type == "image"
    assert "crashed" in act.content[0].text and "Not done after that: 2" in act.content[0].text
    assert "It happens every time" in end.content[0].text
    assert len(list((tmp_path / ".playtester" / "runs").glob("*/report.html"))) == 1


def test_an_agent_that_leaves_still_gets_a_report(tmp_path: Path) -> None:
    from playtester.agents.mcp import Table

    table = Table(Plan("mcp", root=tmp_path), lantern)
    assert not table.call("start_playtest", {}).is_error
    blocked = table.call(
        "act", {"actions": [{"name": "listen"}, {"name": "move", "arguments": {"direction": "x"}}]}
    )
    assert not blocked.is_error and "must be one of" in blocked.text and "Oil: 27" in blocked.text
    table.close()
    report = next((tmp_path / ".playtester" / "runs").glob("*/report.json"))
    assert "left" in json.loads(report.read_text(encoding="utf-8"))["players"][0]["ended"]


def test_a_slow_start_does_not_block_the_agent(tmp_path: Path) -> None:
    from playtester.agents.mcp import Table

    ready = threading.Event()

    def slow():
        ready.wait(10)
        return lantern()

    table = Table(Plan("mcp", root=tmp_path), slow, wait=0.05)
    assert "still starting" in table.call("start_playtest", {}).text
    ready.set()
    # The start ends while the agent thinks, before it asks again.
    table._starting.join(10)
    assert "The game's actions" in table.call("start_playtest", {}).text
    assert "running already" in table.call("start_playtest", {}).text
    table.close()


# A person's email address


class GuestBook:
    """A game that asks for an address."""

    name = "Guest book"
    actions = ({"name": "sign", "parameters": {"properties": {"text": {"type": "string"}}}},)

    def reset(self, seed=0):
        self.signed = []

    def act(self, name, arguments):
        self.signed.append(arguments["text"])

    def observe(self):
        return {"text": f"Write to keeper@inn.net, or sign. Signed: {self.signed}"}


def test_an_address_that_the_game_has_not_shown_stays_out(tmp_path: Path) -> None:
    s = session(tmp_path, lambda: open_game(GuestBook), guarded=True)
    mine = "Some.Body+x@mail.elsewhere.org"
    refused = s.call("sign", {"text": f"I am {mine}"})
    assert refused.is_error and "make one up" in refused.text and mine not in refused.text
    assert s.call(OTHER, {"name": "sign", "arguments": {"text": mine}}).is_error and s.actions == 0
    for fine in ("keeper@inn.net", "me@example.com", "no address @ all"):
        assert not s.call("sign", {"text": fine}).is_error
    s.said(f"I nearly wrote {mine}.")
    s.thought(mine)
    s.call(NOTE, {"kind": "idea", "about": "book", "text": f"It wants {mine}, not keeper@inn.net."})
    s.call(FINISH, {**LAST, "summary": mine})
    text = (tmp_path / "transcript.jsonl").read_text(encoding="utf-8")
    assert "elsewhere" not in text and s.review is not None and "elsewhere" not in str(s.review)
    assert "I nearly wrote [an email address]." in text and "not keeper@inn.net." in text


def test_moves_from_a_file_are_the_makers_own(tmp_path: Path) -> None:
    s = session(tmp_path, lambda: open_game(GuestBook))
    assert not s.call("sign", {"text": "me@mail.elsewhere.org"}).is_error


def test_the_transcript_keeps_the_clock_of_the_game(tmp_path: Path) -> None:
    class Clock:
        actions = ({"name": "tick"},)

        def reset(self) -> None:
            self.now = 0.0

        def act(self, name: str, arguments: dict) -> None:
            self.now += 1.5

        def observe(self) -> dict:
            return {"text": "Tick.", "time": self.now}

    playtester.run("random", game=Clock, max_actions=2, out=tmp_path / "out")
    steps = [line for line in lines_of(tmp_path / "out") if line["type"] == "step"]
    assert [step["game_time"] for step in steps] == [0, 1.5, 3]
