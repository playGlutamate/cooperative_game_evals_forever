"""Ctrl+C, or a time limit of whoever started a command, ends its attempts at once. A model costs money."""

import _thread
import asyncio
import os
import signal
import subprocess
import threading
import time

import pytest

from core import cli, runner
from core.tasks import REPO
from tests.test_openai_agent import StubServer, needs_docker, says


@pytest.fixture(autouse=True)
def heeds_ctrl_c():
    """A shell script that starts the tests with `&` has them, and all they start, ignore Ctrl+C."""
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, before)


@pytest.mark.parametrize("parallel", [1, 2])
def test_an_interrupt_ends_what_goes_on_and_what_waits(monkeypatch, capsys, parallel):
    monkeypatch.setattr(runner, "end_gradings", lambda: None)
    begun, closed, both = [], [], threading.Event()

    async def attempt(name):
        begun.append(name)
        if len(begun) == parallel:
            both.set()
        try:
            await asyncio.sleep(60)
        finally:
            closed.append(name)  # here the containers close

    def interrupt():
        both.wait(10)
        _thread.interrupt_main()  # as Ctrl+C does, on Windows too

    threading.Thread(target=interrupt).start()
    clock = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        list(cli._each(lambda name: runner._to_the_end(attempt(name)), ["a", "b", "c"], parallel))
    assert time.monotonic() - clock < 10
    assert sorted(begun) == sorted(closed) == ["a", "b", "c"][:parallel]
    assert "Stopping" in capsys.readouterr().err
    assert not runner._going


def test_an_interrupt_while_a_result_is_read_ends_the_others_too(monkeypatch):
    monkeypatch.setattr(runner, "end_gradings", lambda: None)
    both, closed = threading.Barrier(2), []

    async def attempt(name):
        if name == "slow":
            both.wait(10)
            try:
                await asyncio.sleep(60)
            finally:
                closed.append(name)
        else:
            await asyncio.to_thread(both.wait, 10)

    clock = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        for _ in cli._each(lambda name: runner._to_the_end(attempt(name)), ["quick", "slow"], 2):
            raise KeyboardInterrupt
    assert time.monotonic() - clock < 10 and closed == ["slow"]


def test_results_come_as_they_are_ready_and_a_failure_is_raised():
    assert sorted(cli._each(lambda n: n * 2, [1, 2, 3], 2)) == [2, 4, 6]
    with pytest.raises(ZeroDivisionError):
        list(cli._each(lambda n: 1 / n, [0], 1))


@needs_docker
@pytest.mark.parametrize("name", ["SIGINT", "SIGTERM"])
def test_a_run_that_is_stopped_leaves_no_model_and_no_container(name):
    model = f"stopped-by-{name.lower()}"
    with StubServer(says(None, ("bash", {"command": "sleep 100"}))) as server:
        env = {**os.environ, "OPENAI_BASE_URL": server.url}
        # Through `uv run`, as people start it: it may pass each signal on twice.
        command = ["uv", "run", "--no-sync", "python", "-m", "core.cli", "run", "safe_till_dawn"]
        with subprocess.Popen(
            [*command, "--model", f"openai:{model}"],
            cwd=REPO, env=env, stderr=subprocess.PIPE, encoding="utf-8",
        ) as process:  # fmt: skip
            deadline = time.monotonic() + 100
            while not server.requests and process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.2)
            asked = len(server.requests)
            for _ in range(2):
                process.send_signal(getattr(signal, name))
                time.sleep(0.05)
            told = process.communicate(timeout=60)[1]
        assert asked == 1, told
        assert process.returncode == 128 + getattr(signal, name)
        assert "Stopping" in told and "Traceback" not in told
        time.sleep(1)
        assert len(server.requests) == asked
    assert not list((REPO / "runs").glob(f"*-{model}"))
    mine = ["docker", "ps", "-q", "--filter", "ancestor=cge/playglutamate/deeproot/safe_till_dawn:workspace"]
    deadline = time.monotonic() + 100  # the same test with the other signal may use one right now
    while subprocess.run(mine, capture_output=True, check=True).stdout.strip():
        assert time.monotonic() < deadline
        time.sleep(0.5)
