"""A tiny repository in a temporary folder: one counting game, two tasks and one posted rollout."""

import json
import socket
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from core import tasks
from core.probes import load_environment
from core.submissions import SUBMISSION, pack
from interfaces import Action, AgentUsage, Replay, ReplayStep, RolloutRecord, Verdict

ENVIRONMENT_ID = "someone/counter"
MODEL = "claude-test-1"
RUN_ID = "20260101T000000Z-count_up-claude-test-1"

ENVIRONMENT_TOML = """
schema = "cge-environment/1"
id = "someone/counter"
version = "1.0.0"
title = "Counter"
description = "Count to three."
entrypoint = "cge_test_counter:Counter"
"""

GAME = """
import io

from PIL import Image

from interfaces import GameEnvironment, Status, StepResult


class Counter(GameEnvironment):
    def __init__(self, start=0):
        self.start = start

    def reset(self, seed=0):
        self.count, self.history = self.start, []
        return self.state()

    def step(self, action):
        before = self.count
        if action.name == "add":
            self.history.append(self.count)
            self.count += 1
        elif self.history:
            self.count = self.history.pop()
        return StepResult(self.state(), self.status(), self.count != before)

    def state(self):
        return {"count": self.count, "undo": list(self.history)}

    def load_state(self, state):
        self.count, self.history = state["count"], list(state.get("undo", []))

    def status(self):
        return Status.WON if self.count == 3 else Status.PLAYING

    def action_names(self):
        return ("add", "undo")

    def render_png(self):
        out = io.BytesIO()
        Image.new("RGB", (80, 40), (60 * self.count, 0, 0)).save(out, "PNG")
        return out.getvalue()
"""

TASK_TOML = """
schema = "cge-task/1"
id = "someone/counter/{name}"
version = "1.0.0"
title = "Count"
kind = "session"
capabilities = ["{capability}"]

[agent]
max_turns = 5
timeout_sec = 60

[verifier]
timeout_sec = 10
"""


def play(environment, names):
    """A replay that leaves undo history out of its states, as real ones do."""

    def view():
        return {"count": environment.state()["count"]}

    environment.reset()
    start = view()
    steps = []
    for name in names:
        if name in environment.action_names():
            environment.step(Action(name))
        steps.append(ReplayStep(Action(name), view()))
    return Replay(ENVIRONMENT_ID, "1.0.0", start, tuple(steps), environment.status())


def make_record(task, /, **changes):
    fields = {
        "run_id": RUN_ID,
        "task": task.id,
        "task_version": task.version,
        "task_hash": task.hash(),
        "environment_version": "1.0.0",
        "model": MODEL,
        "effort": "default",
        "started_at": "2026-01-01T00:00:00+00:00",
        "duration_sec": 1.5,
        "status": "completed",
        "verdict": Verdict(passed=True, reward=1.0, summary="counted to three"),
        "agents": (AgentUsage(1, 3, 100, 10),),
        "final_messages": ("Done.",),
        "has_replay": True,
    }
    return RolloutRecord(**{**fields, **changes})


def hand_in(folder):
    """Something that an agent could have handed in. No grader here reads it."""
    with tempfile.TemporaryDirectory() as made:
        Path(made, "session.json").write_text('{"actions": []}', encoding="utf-8")
        assert pack(Path(made), folder / SUBMISSION)


def write_json(path, value):
    path.write_text(json.dumps(value.to_json()), encoding="utf-8")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "playtest_environments"
    home = root / "so" / "someone" / "counter"
    environment = home / "environment"
    environment.mkdir(parents=True)
    (environment / "environment.toml").write_text(ENVIRONMENT_TOML, encoding="utf-8")
    (environment / "cge_test_counter.py").write_text(GAME, encoding="utf-8")
    monkeypatch.setattr(tasks, "ENVIRONMENTS", root)
    monkeypatch.syspath_prepend(str(environment))
    for name, capability in (
        ("count_up", "interactive_rule_discovery"),
        ("count_together", "multi_agent_coordination"),
    ):
        folder = home / "derived_tasks" / name / "task"
        folder.mkdir(parents=True)
        (folder / "task.toml").write_text(TASK_TOML.format(name=name, capability=capability), "utf-8")
        (folder / "instruction.md").write_text("You are player {{player}}.", encoding="utf-8")
    task = tasks.find_task("count_up")
    rollout = task.rollouts / MODEL / RUN_ID
    rollout.mkdir(parents=True)
    game = load_environment(environment)
    write_json(rollout / "rollout.json", make_record(task))
    hand_in(rollout)
    write_json(rollout / "replay.json", play(game, ["add", "add", "undo", "add", "add"]))
    (rollout / "transcript.jsonl").write_text('{"role":"assistant","text":"I add."}\n', encoding="utf-8")
    return SimpleNamespace(task=task, rollout=rollout, environment=environment, game=game)


@pytest.fixture
def answers_too_early():
    """Whether a server replies before the request's body has come. Windows then loses the reply."""

    def ask(port, path, host=None):
        head = f"POST {path} HTTP/1.1\r\nHost: {host or f'127.0.0.1:{port}'}\r\nContent-Length: 2\r\n\r\n"
        with socket.create_connection(("127.0.0.1", port), timeout=0.3) as client:
            client.sendall(head.encode())
            try:
                return bool(client.recv(1))
            except TimeoutError:
                client.settimeout(10)
                client.sendall(b"{}")
                assert client.recv(1), "no reply at all"
                return False

    return ask
