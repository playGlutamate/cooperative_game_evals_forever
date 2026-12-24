"""From what a player felt to what should change in the game: what is read, refused and written."""

import json
import os
from dataclasses import asdict
from pathlib import Path

import pytest

from playtester.agents.interface import PlayerError, UsageError
from playtester.agents.prices import FREE, claude_price
from playtester.cli import run as cli
from playtester.taste.contract import TASTE_SCHEMA, Improvement, Moment, Taste, Verdict
from playtester.taste.improve import (
    Evidence,
    estimate,
    expected_cost,
    improve,
    load_improvements,
    usefulness,
)
from playtester.taste.source import GameFiles, NotReadable
from tests.playtester.fake_model import FakeModel, call, one_after_the_other, says

CODE = "SPEED = 3\n\n\ndef dig(depth):\n    if depth > 2:\n        return ''  # hard\n    return 'You dig.'\n"
KEY = "sk-ant-abcdefghijklmnopqrstuvwxyz"


def moment(
    action: int = 2, emotion: str = "frustration", strength: float = 0.8, player: str = "1-a"
) -> Moment:
    return Moment(player, action, emotion, strength, "Why does nothing happen?", "digging says nothing")


def a_run(folder: Path, *moments: Moment, game: str = "Hole") -> Path:
    """A run as `playtester run --taste` and `playtester judge` leave it."""
    (folder / "frames").mkdir(parents=True)
    lines = [
        {"type": "run", "run": folder.name, "began": "2026-12-24T17:00:00Z", "seed": 1, "question": "",
         "mode": "single", "feelings": ["fun"], "feelings_when": "during", "show_state": False,
         "actions": ["dig"], "can": [], "game": {"name": game, "version": "", "engine": "", "about": ""},
         "limits": {"actions": 5, "minutes": 5, "cost": 1}},
        {"type": "player", "player": "1-a", "persona": "first-timer", "title": "", "agent": "m",
         "kind": "model", "effort": "", "blindness": None, "at": 0},
        *({"type": "step", "player": "1-a", "step": n, "action": "dig", "arguments": {"depth": n}, "ok": True,
           "error": "", "status": "playing", "text": f"screen {n}", "events": [], "problems": [],
           "state": None, "frame": None, "place": "x", "seconds": 0.1, "at": n} for n in range(1, 20)),
        {"type": "said", "player": "1-a", "text": "Why does nothing happen?", "at": 20},
        {"type": "done", "interrupted": False},
    ]  # fmt: skip
    (folder / "transcript.jsonl").write_text("".join(json.dumps(line) + "\n" for line in lines))
    verdicts = (Verdict("feedback", 0.2, "The spade is silent."),)
    taste = Taste(folder.name, game, "m", "j", "It dug in vain.", moments or (moment(),), verdicts)
    (folder / "taste.json").write_text(json.dumps({"schema": TASTE_SCHEMA, **asdict(taste)}))
    return folder


@pytest.fixture
def game(tmp_path: Path) -> Path:
    folder = tmp_path / "game"
    (folder / "src").mkdir(parents=True)
    (folder / "src" / "hole.py").write_text(CODE)
    (folder / "playtester.toml").write_text('[game]\ncommand = "python src/hole.py"\n')
    return folder


def idea(**other: object) -> dict:
    return {
        "title": "Say why the spade stops", "problem": "dig returns nothing below 2.",
        "change": "In `dig(depth)`, return 'Rock. You need a pick.' instead of an empty text.",
        "files": ["src/hole.py"], "moments": [0], "helps": ["people", "agents"], "effort": "small",
        "check": "No player asks why nothing happens.", **other,
    }  # fmt: skip


def hand_in(*ideas: object, set_aside: tuple = ()) -> dict:
    return says("", call("hand_in", improvements=list(ideas), set_aside=list(set_aside)))


READ = says("", call("read_file", path="src/hole.py"))


def ask(monkeypatch: pytest.MonkeyPatch, runs: Path | list[Path], game: Path, *messages: dict) -> FakeModel:
    with FakeModel(one_after_the_other(*messages)) as server:
        monkeypatch.setenv("OPENAI_BASE_URL", server.url)
        improve(runs, game, "openai:small-one", price=FREE)
    return server


def results(server: FakeModel) -> list[str]:
    """What the model's tools have answered."""
    return [m["content"] for m in server.requests[-1]["messages"] if m["role"] == "tool"]


def test_a_finding_becomes_an_improvement_with_its_proof(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = a_run(tmp_path / "one")
    aside = {"moments": [0], "whose": "player", "why": "It did not look."}
    keep = {"moments": [0], "whose": "keep", "why": "The digging itself."}
    look = says("", call("look_at_moment", moment=0), call("search", words="# HARD"), call("list_files"))
    server = ask(
        monkeypatch, run, game, look, READ, hand_in(idea(files=["./src/hole.py"]), set_aside=(aside, keep))
    )
    (one,) = load_improvements(run)
    assert one.files == ("src/hole.py",) and one.moments == (0,) and one.effort == "small"
    data = json.loads((run / "improvements.json").read_text())
    assert data["improvements"][0]["evidence"][0]["quote"] == "Why does nothing happen?"
    assert data["set_aside"][0]["whose"] == "player" and data["dropped"] == []
    text = (run / "improvements.md").read_text()
    assert "Say why the spade stops" in text and "not a measure of fun" in text and "It did not look." in text
    assert "## What to keep\n\nThe digging itself." in text
    prompt = server.requests[0]["messages"][1]["content"]
    assert "Why does nothing happen?" in prompt and "The spade is silent." in prompt and "src/" in prompt
    around = server.requests[1]["messages"][3:]
    assert "screen 6" in around[0]["content"] and "screen 7" not in around[0]["content"]
    assert "src/hole.py:6:" in around[1]["content"]


def test_the_model_gets_five_tools_and_none_that_writes(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = {p: p.read_bytes() for p in game.rglob("*") if p.is_file()}
    server = ask(
        monkeypatch, a_run(tmp_path / "one"), game, says("", call("write_file", path="x")), hand_in()
    )
    names = [t["function"]["name"] for t in server.requests[0]["tools"]]
    assert names == ["list_files", "search", "read_file", "look_at_moment", "hand_in"]
    assert "no tool" in results(server)[0]
    assert {p: p.read_bytes() for p in game.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize(
    ("wrong", "why"),
    [
        ({"files": ["src/gone.py"]}, "no file 'src/gone.py'"),
        ({"files": ["../../etc/passwd"]}, "no file"),
        ({"files": []}, "`files` is empty"),
        ({"moments": [7]}, "moments that exist"),
        ({"moments": [-1]}, "moments that exist"),
        ({"moments": []}, "moments that exist"),
        ({"moments": ["0"]}, "must be of type integer"),
        ({"change": "Make it more fun and engaging."}, "too vague"),
        ({"change": "Improve `the experience` a lot."}, "too vague"),
        ({"effort": "tiny"}, "must be one of"),
        ({"helps": ["cats"]}, "must be one of"),
        ({"helps": []}, "`helps` must name"),
        ({"check": " "}, "`check` is empty"),
    ],
)
def test_what_is_not_concrete_goes_back_once_and_then_falls_out(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch, wrong: dict, why: str
) -> None:
    run = a_run(tmp_path / "one")
    bad = idea(**{"title": "The bad one", **wrong})
    server = ask(monkeypatch, run, game, READ, hand_in(bad, idea()), hand_in(bad, idea()))
    assert why in results(server)[1]
    assert [i.title for i in load_improvements(run)] == ["Say why the spade stops"]
    (dropped,) = json.loads((run / "improvements.json").read_text())["dropped"]
    assert "The bad one" in dropped and why in dropped


def test_a_corrected_answer_counts_whole(tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = a_run(tmp_path / "one")
    server = ask(monkeypatch, run, game, hand_in(idea()), READ, hand_in(idea()))
    assert "you have not read src/hole.py" in results(server)[0]
    assert len(load_improvements(run)) == 1
    assert json.loads((run / "improvements.json").read_text())["dropped"] == []


def test_a_change_to_the_playtest_is_none_to_the_game(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    read = says("", call("read_file", path="playtester.toml"))
    prompt = idea(files=["playtester.toml"], change="Say more in `command`.")
    server = ask(monkeypatch, a_run(tmp_path / "one"), game, read, hand_in(prompt), hand_in())
    assert "not the game" in results(server)[1]


def test_no_improvement_is_an_answer(tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = a_run(tmp_path / "one")
    ask(monkeypatch, run, game, hand_in())
    assert load_improvements(run) == ()
    assert "proposes no change" in (run / "improvements.md").read_text()


def test_no_answer_is_a_failure_and_writes_nothing(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = a_run(tmp_path / "one")
    with pytest.raises(PlayerError, match="no improvements were handed in"):
        ask(monkeypatch, run, game, says("Looks nice."))
    assert not (run / "improvements.json").exists()


def test_what_many_players_felt_comes_first(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # In four runs the player was mildly annoyed by the spade. In the last, it also hated the speed.
    runs = [a_run(tmp_path / f"run-{n}", moment(strength=0.5)) for n in range(4)]
    runs.append(
        a_run(tmp_path / "run-4", moment(3, strength=1.0), moment(4, strength=1.0), moment(strength=0.5))
    )
    one = idea(title="One player's wish", moments=[4, 5], change="Set `SPEED` to 5.")
    all_of_them = idea(title="Everybody's wish", moments=[0, 1, 2, 3, 6], effort="large")
    ask(monkeypatch, runs, game, READ, hand_in(one, all_of_them))
    first, second = load_improvements(runs[-1])
    assert (first.title, second.title) == ("Everybody's wish", "One player's wish")
    # Counted in the last run, while the file has the proof from all of them.
    assert first.moments == (2,) and second.moments == (0, 1)
    entry = json.loads((runs[-1] / "improvements.json").read_text())["improvements"][0]
    assert entry["players"] == 5 and [e["run"] for e in entry["evidence"]] == [r.name for r in runs]
    assert not (runs[0] / "improvements.json").exists()


def test_the_same_finding_is_worth_more_with_less_effort() -> None:
    evidence = [Evidence("r", 0, moment(strength=0.6)), Evidence("r", 1, moment(strength=0.9))]

    def worth(effort: str, *moments: int) -> float:
        return usefulness(Improvement("", "", "", (), moments, (), effort, ""), evidence)

    assert worth("small", 0) > worth("medium", 0) > worth("large", 0)
    assert worth("small", 1) > worth("small", 0)


def test_runs_that_cannot_be_used(tmp_path: Path, game: Path) -> None:
    run, other = a_run(tmp_path / "one"), a_run(tmp_path / "two", game="Chess")
    with pytest.raises(UsageError, match="different games"):
        improve([run, other], game)
    (run / "taste.json").unlink()
    with pytest.raises(UsageError, match="not judged") as raised:
        improve(run, game)
    assert "playtester judge" in raised.value.fix
    with pytest.raises(UsageError, match="cannot read code"):
        improve(other, game, "random")


# The game's files


def test_nothing_outside_the_folder_and_no_secret_can_be_read(tmp_path: Path, game: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "diary.txt").write_text("private")
    (game / "link.txt").symlink_to(outside / "diary.txt")
    (game / "linked").symlink_to(outside, target_is_directory=True)
    (game / ".git").mkdir()
    (game / ".git" / "config").write_text("private")
    for name in (".env", "prod.env", "id_rsa", "server.pem", "credentials.json", "secrets.toml"):
        (game / name).write_text("private")
    files = GameFiles(game)
    assert files.paths == ("playtester.toml", "src/hole.py")
    assert "does not stand" in files.search("private")
    for path in (
        "link.txt", "linked/diary.txt", ".env", ".git/config", "id_rsa", "../outside/diary.txt",
        "src/../../outside/diary.txt", str(outside / "diary.txt"), "/etc/passwd", "", ".", "src",
    ):  # fmt: skip
        with pytest.raises(NotReadable):
            files.read(path)
    for folder in ("..", "/", "linked", ".git"):
        with pytest.raises(NotReadable):
            files.list("nowhere" if folder == "/" else folder)


def test_a_file_that_becomes_a_link_is_not_followed(tmp_path: Path, game: Path) -> None:
    (tmp_path / "diary.txt").write_text("private")
    files = GameFiles(game)
    (game / "src" / "hole.py").unlink()
    os.symlink(tmp_path / "diary.txt", game / "src" / "hole.py")
    with pytest.raises(NotReadable, match="link"):
        files.read("src/hole.py")


def test_secrets_in_the_code_are_hidden(game: Path) -> None:
    pem = "-----BEGIN RSA PRIVATE KEY-----\nabc\ndef\n-----END RSA PRIVATE KEY-----"
    (game / "net.py").write_text(f'A = "{KEY}"\napi_key = "hunter2hunter2"\n{pem}\nlast = 1\n')
    files = GameFiles(game)
    text = files.read("net.py")
    assert KEY not in text and "hunter2" not in text and "abc" not in text
    assert "7\tlast = 1" in text  # The lines keep their numbers.
    assert "does not stand" in files.search("hunter2")


def test_large_and_strange_files(game: Path) -> None:
    (game / "picture.png").write_bytes(b"\x89PNG\0\0")
    (game / "long.txt").write_text("".join(f"line {n}\n" for n in range(1000)) + "x" * 5000)
    files = GameFiles(game)
    with pytest.raises(NotReadable, match="not a text"):
        files.read("picture.png")
    assert "lines 1 to 400 of 1001" in files.read("long.txt", 1, 9999)
    assert files.read("long.txt", 1001).endswith("(5000 characters)")
    assert files.read("long.txt", 5000) == "long.txt has 1001 lines."
    assert files.search("line").endswith("narrower.")


# The command


def test_the_command_says_what_it_costs_and_asks(
    tmp_path: Path, game: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run = a_run(game / ".playtester" / "runs" / "20261224-170000")
    monkeypatch.chdir(game)
    assert cli(["improve", "--estimate"]) == 0
    assert "never" not in capsys.readouterr().err
    monkeypatch.setattr("sys.stdin", None)
    assert cli(["improve"]) == 2
    assert "--yes" in capsys.readouterr().err
    with FakeModel(one_after_the_other(READ, hand_in(idea()))) as server:
        monkeypatch.setenv("OPENAI_BASE_URL", server.url)
        assert cli(["improve", run.name, "--model", "openai:small-one", "--price", "free"]) == 0
    printed = capsys.readouterr().out
    assert (
        "1 improvement to the game" in printed and "Say why the spade stops (small: src/hole.py)" in printed
    )


def test_a_guess_of_the_cost(tmp_path: Path) -> None:
    price = claude_price("claude-opus-5-6")
    assert price is not None
    assert estimate(60, FREE).high == 0
    for guess in (estimate(60), expected_cost(a_run(tmp_path / "one"), price)):
        assert 0 < guess.low < guess.high < 3
