"""Early warnings. Environment probes check determinism; sandbox probes check that isolation still holds."""

from __future__ import annotations

import importlib
import random
import sys
import tomllib
from pathlib import Path

from core.containers import LIMITS, docker
from interfaces import Action, Check, GameEnvironment

PROBE_IMAGE = "python:3.12-slim"
STEPS = 200


def load_environment(directory: Path) -> GameEnvironment:
    """Import an environment from its `environment.toml` entrypoint."""
    data = tomllib.loads((directory / "environment.toml").read_text(encoding="utf-8"))
    module, _, name = str(data["entrypoint"]).partition(":")
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    environment = getattr(importlib.import_module(module), name)()
    if not isinstance(environment, GameEnvironment):
        raise TypeError(f"{data['entrypoint']} is not a GameEnvironment")
    return environment


def _play(environment: GameEnvironment, actions: list[Action]) -> list[str]:
    environment.reset(seed=7)
    hashes = [environment.state_hash()]
    for action in actions:
        environment.step(action)
        hashes.append(environment.state_hash())
    return hashes


def probe_environment(directory: Path) -> list[Check]:
    first, second = load_environment(directory), load_environment(directory)
    rng = random.Random(7)
    actions = [Action(rng.choice(first.action_names())) for _ in range(STEPS)]
    original = _play(first, actions)
    checks = [Check("same actions give the same states", original == _play(second, actions))]
    middle = STEPS // 2
    _play(second, actions[:middle])
    saved = second.state()
    second.reset(seed=1)
    second.load_state(saved)
    resumed = [second.state_hash()]
    for action in actions[middle:]:
        second.step(action)
        resumed.append(second.state_hash())
    checks.append(Check("a saved state resumes exactly", resumed == original[middle:]))
    return checks


SANDBOX_SCRIPT = """
import os, socket
routes = open('/proc/net/route').read().strip().splitlines()[1:]
print('network', not routes)
try:
    socket.create_connection(('1.1.1.1', 53), 2); print('outbound', False)
except OSError:
    print('outbound', True)
print('memory', open('/sys/fs/cgroup/memory.max').read().strip() == str(768 * 1024 * 1024))
print('pids', open('/sys/fs/cgroup/pids.max').read().strip() == '256')
print('secrets', not any('TOKEN' in k or 'API_KEY' in k for k in os.environ))
print('socket', not os.path.exists('/var/run/docker.sock'))
"""


def probe_sandbox() -> list[Check]:
    output = docker("run", "--rm", *LIMITS, PROBE_IMAGE, "python", "-c", SANDBOX_SCRIPT, timeout=180)
    results = dict(line.split() for line in output.stdout.decode().splitlines())
    expected = ("network", "outbound", "memory", "pids", "secrets", "socket")
    return [Check(f"sandbox {name}", results.get(name) == "True") for name in expected]
