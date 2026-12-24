import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from core import training
from core.errors import UsageError

SCRIPT = """
import json, sys
from pathlib import Path
folder = Path(sys.argv[sys.argv.index("--out") + 1])
folder.mkdir(parents=True, exist_ok=True)
(folder / "told.json").write_text(json.dumps(sys.argv[1:]))
sys.exit(3 if "--new" in sys.argv else 0)
"""


@pytest.fixture
def game(repo):
    (repo.environment / "learn.py").write_text(SCRIPT, encoding="utf-8")
    with (repo.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('\n[train]\nscript = "learn.py"\n')
    return repo


def own_port():
    """`free_port` gives the usual port to all who ask before one of them uses it, as parallel tests do."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def run(*words):
    parser = argparse.ArgumentParser()
    training.add_commands(parser.add_subparsers(required=True))
    args = parser.parse_args(["train", *map(str, words)])
    return args.run(args)


def test_the_trainer_of_the_game_gets_the_folder_and_the_options(game, tmp_path):
    folder = tmp_path / "bot"
    assert run("counter", "--quick", "--rounds", 3, "--seed", 7, "--out", folder)
    told = json.loads((folder / "told.json").read_text())
    assert told == ["--out", str(folder), "--seed", "7", "--rounds", "3", "--quick"]


def test_a_part_of_the_bot_can_be_trained_alone(game, tmp_path):
    (game.environment / "part.py").write_text(SCRIPT.replace("told.json", "part.json"), encoding="utf-8")
    with (game.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('\n[train.parts]\nfight = "part.py"\n')
    assert run("counter", "--only", "fight", "--out", tmp_path / "bot")
    assert (tmp_path / "bot" / "part.json").is_file()
    with pytest.raises(UsageError, match="Did you mean fight"):
        run("counter", "--only", "figth")


def test_afterwards_signals_mean_what_they_did_before(game, tmp_path):
    before = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)
    run("counter", "--out", tmp_path / "bot")
    assert (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)) == before


def test_a_trainer_that_fails_is_not_a_success(game, tmp_path):
    assert not run("counter", "--new", "--out", tmp_path / "bot")


def test_a_game_without_a_trainer_is_refused(repo):
    with pytest.raises(UsageError, match="no bot can be trained"):
        run("counter")


def test_a_page_runs_beside_the_trainer_and_ends_with_it(game, tmp_path):
    """The page here ends by itself, as if somebody had stopped it."""
    page = "import sys\nfrom pathlib import Path\n"
    page += "Path(sys.argv[1] + '.page').write_text(' '.join(sys.argv[2:]))\n"
    (game.environment / "page.py").write_text(page, encoding="utf-8")
    with (game.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('page = "page.py"\n')
    port = own_port()
    assert run("counter", "--out", tmp_path / "bot", "--port", port, "--no-open")
    assert (tmp_path / "bot.page").read_text() == f"--port {port}"


@pytest.mark.skipif(sys.platform == "win32", reason="sends the signals of Linux and macOS")
@pytest.mark.parametrize("stop", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("learner", ["deeproot", "teach_a_worm"])
def test_a_stop_in_the_background_ends_the_trainer_and_the_page(tmp_path, stop, learner):
    """A shell script starts the command, deaf to Ctrl+C, and only that one process is told to stop."""
    folder, said = tmp_path / "bot", tmp_path / "said.txt"
    port = own_port()
    command = f"'{sys.executable}' -m core.cli train {learner} --quick --rounds 2000 --no-open"
    script = f"{command} --out '{folder}' --port {port} > '{said}' 2>&1 & echo $!"
    root = Path(training.__file__).parent.parent
    pid = int(subprocess.run(["sh", "-c", script], cwd=root, stdout=subprocess.PIPE, check=True).stdout)
    end = time.monotonic() + 90
    while not ((folder / "state.json").is_file() and training.play.listening(port)):
        assert time.monotonic() < end, "it did not start"
        time.sleep(0.05)
    os.kill(pid, stop)
    end = time.monotonic() + 40
    while training.play.listening(port):
        # A last line that is not "stop" means that the trainer never heard it.
        lines = (folder / "rounds.jsonl").read_text()[-300:]
        assert time.monotonic() < end, f"the page is still there. {lines}\n{said.read_text()[-2000:]}"
        time.sleep(0.05)
    last = json.loads((folder / "rounds.jsonl").read_text().splitlines()[-1])
    assert (last["kind"], set(last)) == ("stop", {"kind", "further"})
    assert last["further"].startswith(f"uv run python -m core.cli train {learner} --rounds ")
