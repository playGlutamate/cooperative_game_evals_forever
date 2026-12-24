"""What a newcomer types first, and what they see when something is missing or misspelled."""

import os
import shutil
import subprocess
import sys
from pathlib import PureWindowsPath

import pytest

from core import cli, doctor, play, replay
from core.containers import InfraError
from core.doctor import Need
from core.rollouts import load_catalog
from core.tasks import REPO, UsageError

BUSY = "a busy port"  # `busy` picks the number, as tests that run side by side cannot share one


@pytest.fixture
def busy():
    """Something else is using this port."""
    with play.socket.socket() as taken:
        taken.bind((play.HOST, 0))
        taken.listen()
        yield str(taken.getsockname()[1])


@pytest.mark.parametrize("words", [["replay", "--gif"], ["replay", "--html"], ["chart", "--model", "a"]])
def test_a_file_cannot_go_into_a_folder_that_is_not_there(monkeypatch, capsys, words):
    with pytest.raises(SystemExit):
        command(monkeypatch, *words, "nowhere/file")
    assert "there is no folder nowhere" in capsys.readouterr().err


@pytest.fixture
def machine(monkeypatch):
    """Replace what each goal finds, so that tests do not depend on this machine."""

    def set_needs(**needs):
        for goal in doctor.GOALS:
            found = needs.get(goal, [Need("something", ok=True)])
            monkeypatch.setitem(doctor.NEEDS, goal, lambda found=found: found)

    return set_needs


def command(monkeypatch, *words):
    monkeypatch.setattr(sys, "argv", ["cli", *words])
    return cli.main()


def test_no_command_shows_where_to_start(monkeypatch, capsys):
    assert command(monkeypatch) == 0
    assert "New here?" in capsys.readouterr().out


def test_doctor_names_the_fix_and_only_suggests_what_works(machine, monkeypatch, capsys):
    machine(check=[Need("Docker", ok=False, detail="not answering", fix="start it")])
    assert command(monkeypatch, "doctor") == 0
    out = capsys.readouterr().out
    assert "MISSING Docker: not answering\n          fix: start it" in out
    assert doctor.NEXT["play"] in out
    # Running a model needs Docker too, so it is not offered even though its own needs are met.
    assert doctor.NEXT["check"] not in out and doctor.NEXT["run"] not in out


def test_doctor_with_a_goal_fails_until_that_goal_is_ready(machine, monkeypatch):
    machine(check=[Need("Docker", ok=False)])
    assert command(monkeypatch, "doctor", "play") == 0
    assert command(monkeypatch, "doctor", "check") == 1
    assert command(monkeypatch, "doctor", "run") == 1
    machine()
    assert command(monkeypatch, "doctor", "run") == 0


def test_a_game_that_needs_setup_does_not_hold_anyone_back(machine, monkeypatch, capsys):
    machine(play=[Need("game", ok=False, detail="needs setup", fix="build.sh", optional=True)])
    assert command(monkeypatch, "doctor", "play") == 0
    assert "skipped game: needs setup\n          fix: build.sh" in capsys.readouterr().out


def test_every_setup_script_named_by_a_game_exists():
    for file in REPO.glob("playtest_environments/*/*/*/environment/environment.toml"):
        need = doctor._unset_game("game", file, "it broke")
        assert need.optional
        if need.fix:
            assert (REPO / need.fix.split()[0]).is_file()


@pytest.mark.parametrize(
    ("error", "platform", "fix"),
    [
        ("permission denied while trying to connect", "linux", "usermod"),
        ("failed to connect to the docker API", "linux", "systemctl start docker"),
        ("failed to connect to the docker API", "darwin", "open -a Docker"),
        ("failed to connect to the docker API", "win32", "Docker Desktop"),
    ],
)
def test_the_docker_fix_fits_the_problem(error, platform, fix):
    assert fix in doctor.docker_fix(error, platform)


def test_docker_missing_and_docker_stopped_are_told_apart(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    assert doctor._docker().detail == "not installed"
    monkeypatch.setattr(doctor.shutil, "which", lambda name: "/usr/bin/docker")

    def refuse(*args, **kwargs):
        raise InfraError("docker version failed: permission denied")

    monkeypatch.setattr(doctor, "docker", refuse)
    assert "usermod" in doctor._docker().fix


@pytest.mark.parametrize(("answer", "ok"), [(b"linux 29.1.0\n", True), (b"windows 29.1.0\n", False)])
def test_docker_must_run_linux_containers(monkeypatch, answer, ok):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: "/usr/bin/docker")
    monkeypatch.setattr(
        doctor, "docker", lambda *words, **options: subprocess.CompletedProcess(words, 0, answer)
    )
    need = doctor._docker()
    assert need.ok is ok
    assert need.detail == "29.1.0" if ok else "Switch to Linux containers" in need.fix


@pytest.mark.parametrize(
    ("printed", "ok"),
    [
        ('{"loggedIn": true, "email": "someone@example.com"}', True),
        ('{"loggedIn": false}', False),
        ("a newer format", False),
    ],
)
def test_the_login_check_never_shows_the_account(monkeypatch, printed, ok):
    monkeypatch.setattr(doctor, "_claude", lambda: "/bin/claude")
    done = subprocess.CompletedProcess([], 0, stdout=printed.encode())
    monkeypatch.setattr(doctor.subprocess, "run", lambda *a, **k: done)
    need = doctor._login()
    assert need.ok is ok
    assert "someone" not in repr(need)
    assert ok or "auth login" in need.fix


def test_work_that_needs_docker_stops_before_it_starts(machine, repo, monkeypatch, capsys):
    machine(check=[Need("Docker", ok=False, fix="start it")])
    monkeypatch.setattr(cli, "check", lambda task: pytest.fail("started anyway"))
    monkeypatch.setattr(cli, "record_rollout", lambda *a: pytest.fail("started anyway"))
    for words in (["check", "count_up"], ["run", "count_up", "--model", "claude-test-1"]):
        assert command(monkeypatch, *words) == 1
        assert "fix: start it" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("words", "message"),
    [
        (["check", "count_upp"], "Did you mean count_up"),
        (["check", "zzz"], "There is: count_together, count_up."),
        (["run", "count_up", "--model", "a", "--model", "b"], "for one player"),
        (["replay", "count_uq"], "Did you mean count_up"),
        (["replay", "no/such/folder/here"], "no folder or file"),
        (["replay", "count_together"], "no game has been posted"),
        (["replay", "count_up", "--model", "other"], "called 'other'"),
        (["play", "countre"], "no game called"),
        (["replay", "counter"], "Its tasks are: count_together, count_up"),
        (["probe", "countre"], "Did you mean counter"),
        (["replay", "missing.json"], "no folder or file"),
        (["replay", "count_up", "--no-open", "--port", BUSY], "Try another with --port"),
        (["regrade", "nope"], "not a saved run"),
        (["catalog", "--task", "count_upp"], "Did you mean count_up"),
        (["catalog", "--capability", "multi_agent_coord"], "Did you mean multi_agent_coordination"),
        (["run", "count_up", "--model", "openai:"], "needs the name of a model"),
    ],
)
def test_a_wrong_name_is_one_line_with_a_suggestion(repo, busy, monkeypatch, capsys, words, message):
    assert command(monkeypatch, *(busy if word == BUSY else word for word in words)) == 1
    err = capsys.readouterr().err
    assert err.startswith("error: ") and message in err and "Traceback" not in err


def test_replay_finds_the_best_game_posted_for_a_task(repo):
    assert replay.find_rollout("count_up") == repo.rollout
    assert replay.find_rollout(str(repo.rollout)) == repo.rollout
    (repo.rollout / "replay.json").unlink()
    with pytest.raises(UsageError, match="nothing to watch"):
        replay.find_rollout(str(repo.rollout))


def test_replay_finds_your_own_newest_attempt_when_none_is_posted(repo, tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "OWN_RUNS", tmp_path / "runs")
    for day in ("20260101T000000Z", "20260102T000000Z"):
        shutil.copytree(repo.rollout, tmp_path / "runs" / f"{day}-count_up-m" / "rollout")
    assert replay.find_rollout("count_up") == repo.rollout
    shutil.rmtree(repo.rollout)
    assert replay.find_rollout("count_up").parent.name == "20260102T000000Z-count_up-m"
    with pytest.raises(UsageError, match="by a model called 'nobody'"):
        replay.find_rollout("count_up", "nobody")


def test_the_first_things_to_try_exist():
    assert (replay.find_rollout(replay.FIRST_WATCH) / "replay.json").is_file()
    assert play.find_game(play.FIRST_GAME).is_file()


def test_one_game_can_be_probed_without_docker(repo, monkeypatch, capsys):
    monkeypatch.setattr(cli, "probe_sandbox", lambda: pytest.fail("used Docker"))
    assert command(monkeypatch, "probe", "counter") == 0
    assert capsys.readouterr().out.count("ok   ") == 2


def test_a_game_without_a_page_says_so(repo):
    script = repo.environment / "play.py"
    script.write_text("", encoding="utf-8")
    with pytest.raises(UsageError, match="cannot be played by hand"):
        play.find_game("counter")
    with (repo.environment / "environment.toml").open("a", encoding="utf-8") as file:
        file.write('controls = ["keyboard"]')
    assert play.find_game("counter") == script


def test_a_game_is_played_from_the_terminal():
    words = [sys.executable, "-m", "core.cli", "play", "--moves", "URR"]
    done = subprocess.run(words, cwd=REPO, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    assert '"moves": 3' in done.stdout


def test_a_taken_port_is_avoided(monkeypatch):
    with play.socket.socket() as busy:
        busy.bind((play.HOST, 0))
        busy.listen()
        monkeypatch.setattr(play, "PORT", busy.getsockname()[1])
        assert play.free_port() != play.PORT


@pytest.mark.skipif(sys.platform == "win32", reason="a shell and head, as on Linux and macOS")
def test_output_can_be_cut_short():
    script = f"{sys.executable} -u -m core.cli list | head -n 1"
    done = subprocess.run(["bash", "-c", script], cwd=REPO, capture_output=True, encoding="utf-8")
    assert done.stdout.count("\n") == 1
    assert done.stderr == ""


def test_a_letter_that_the_console_does_not_know_stops_nothing():
    """What Windows does when output goes to a file or another program: an old encoding, and no mercy."""
    code = "from core.cli import _never_fail_to_print as f; f(); print('\u2603 ok')"
    env = os.environ | {"PYTHONIOENCODING": "cp1252:strict"}
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True)
    assert done.stdout.split() == [b"\\u2603", b"ok"], done.stderr


def test_a_port_that_was_asked_for_must_be_free():
    with play.socket.socket() as busy:
        busy.bind((play.HOST, 0))
        busy.listen()
        port = str(busy.getsockname()[1])
        words = [sys.executable, "-m", "core.cli", "play", "--no-open", "--port", port]
        done = subprocess.run(words, cwd=REPO, capture_output=True, encoding="utf-8")
    assert done.returncode == 1
    assert f"port {port} is already in use" in done.stderr


def test_paths_stay_short_enough_for_windows():
    """A longer file would not open on Windows for people whose folder is as long as `doctor` allows."""
    done = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, check=True)
    assert max(map(len, done.stdout.decode().split("\0"))) <= doctor.LONGEST_FILE


def test_doctor_warns_of_a_long_folder_on_windows_only():
    short, long = (
        PureWindowsPath("C:/src/evals"),
        PureWindowsPath("C:/Users/somebody/Documents/projects/evals"),
    )
    assert doctor._short_path(short, "win32") == []
    assert doctor._short_path(long, "linux") == []
    [need] = doctor._short_path(long, "win32")
    assert need.optional and "at most 38 letters" in need.fix


def test_git_keeps_the_line_ends_that_task_hashes_are_made_of():
    assert (REPO / ".gitattributes").read_text("utf-8") == "* text=auto eol=lf\n"


def test_posted_attempts_match_their_tasks_on_this_machine():
    """They do not if Git changed the line ends of the tasks, as on Windows without our settings."""
    catalog = load_catalog()
    versions = {t.id: t.version for t in catalog.tasks}
    same = [r for r in catalog.rollouts if r.record.task_version == versions[r.record.task]]
    assert same and all(r.current for r in same)


def test_a_wrong_name_does_not_list_every_task():
    with pytest.raises(UsageError) as error:
        replay.find_rollout("nope")
    assert "`replay` also takes a rollout folder" in str(error.value)
    assert len(str(error.value)) < 250


def test_a_task_has_the_same_hash_where_paths_sort_without_regard_to_capitals(monkeypatch):
    task = next(t for t in load_catalog().tasks if t.id.endswith("/multi_agent_4p"))
    here = task.hash()
    paths = type(task.directory)
    monkeypatch.setattr(paths, "__lt__", lambda a, b: PureWindowsPath(a) < PureWindowsPath(b))
    files = [p for p in task.directory.rglob("*") if p.is_file()]
    assert sorted(files) != sorted(files, key=lambda p: p.relative_to(task.directory).parts)
    assert task.hash() == here


def test_a_page_opens_at_once_where_looking_up_names_is_slow():
    code = """
import socket, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from core import cli
socket.getfqdn = lambda name="": sys.exit("looked up a name")
cli._serve_without_looking_up_names()
with ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
    print(server.server_name, server.server_port == server.server_address[1])
"""
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=60)
    assert done.stdout.split() == ["127.0.0.1", "True"], done.stderr
