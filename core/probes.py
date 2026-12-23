"""Early warnings. Environment probes check determinism; sandbox probes check that isolation still holds."""

from __future__ import annotations

import importlib
import random
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path

from core.containers import LIMITS, docker
from interfaces import Action, Check, GameEnvironment
from interfaces.serialization import JsonObject, content_hash

PROBE_IMAGE = "python:3.12-slim"
STEPS = 200


class UnavailableError(RuntimeError):
    """This environment needs something that is missing on this machine, such as a compiled library."""


def _settings(directory: Path) -> JsonObject:
    return tomllib.loads((directory / "environment.toml").read_text(encoding="utf-8"))


def load_environment(directory: Path, options: JsonObject | None = None) -> GameEnvironment:
    """Import an environment from its `environment.toml` entrypoint. `options` go to its constructor."""
    data = _settings(directory)
    module, _, name = str(data["entrypoint"]).partition(":")
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    try:
        environment = getattr(importlib.import_module(module), name)(**(options or {}))
    except (ImportError, OSError, RuntimeError) as error:
        raise UnavailableError(
            f"{data['id']} cannot be loaded here: {error}. Its environment/README.md says how to set it up."
        ) from error
    if not isinstance(environment, GameEnvironment):
        raise TypeError(f"{data['entrypoint']} is not a GameEnvironment")
    return environment


type Seen = dict[str, str]


def _seen(environment: GameEnvironment) -> Seen:
    """A hash of each field, so that a difference can be named without keeping every state."""
    return {name: content_hash(value) for name, value in environment.state().items()}


def _play(environment: GameEnvironment, actions: list[Action]) -> list[Seen]:
    environment.reset(seed=7)
    seen = [_seen(environment)]
    for action in actions:
        environment.step(action)
        seen.append(_seen(environment))
    return seen


def _difference(expected: list[Seen], found: list[Seen], hint: str) -> str:
    """Where two games first part, which is usually enough to find out why."""
    for number, (one, other) in enumerate(zip(expected, found, strict=True)):
        if one != other:
            fields = sorted(name for name in one.keys() | other.keys() if one.get(name) != other.get(name))
            return f"{', '.join(map(repr, fields))} differs after {number} actions. {hint}"
    return ""


def probe_environment(directory: Path) -> list[Check]:
    """Probes the default game, then every `[[probe]]` table in `environment.toml`.

    A table has a `name`, the constructor's `options` and, if names alone are not enough to act, `actions` to
    choose from: `{name = "choose", player = 1, args = {choice = 5}}`.
    """
    modes: list[JsonObject] = [{"name": "", "options": {}}, *_settings(directory).get("probe", ())]
    checks: list[Check] = []
    for mode in modes:
        label = f"{mode['name']}: " if mode["name"] else ""
        try:
            found = _probe(directory, dict(mode["options"]), mode.get("actions", ()))
        except UnavailableError as error:
            return [*checks, Check(f"{label}environment loads", passed=False, detail=str(error))]
        checks += [Check(label + c.name, c.passed, c.detail) for c in found]
    return checks


def _probe(directory: Path, options: JsonObject, choices: Sequence[JsonObject]) -> list[Check]:
    first, second = load_environment(directory, options), load_environment(directory, options)
    rng = random.Random(7)
    possible = [Action.from_json(c) for c in choices] or [Action(n) for n in first.action_names()]
    actions = [rng.choice(possible) for _ in range(STEPS)]
    original = _play(first, actions)
    hint = "Take all chance from the seed, and never look at the clock"
    problem = _difference(original, _play(second, actions), hint)
    checks = [Check("same actions give the same states", not problem, problem)]
    middle = STEPS // 2
    _play(second, actions[:middle])
    saved = second.state()
    second.reset(seed=1)
    second.load_state(saved)
    resumed = [_seen(second)]
    for action in actions[middle:]:
        second.step(action)
        resumed.append(_seen(second))
    hint = "Everything that the game remembers has to be in state() and load_state()"
    problem = _difference(original[middle:], resumed, hint)
    checks.append(Check("a saved state resumes exactly", not problem, problem))
    return checks


# The limits are in one place with version 2 of control groups and in another with version 1.
SANDBOX_SCRIPT = """
import os, socket
def limit(*places):
    for place in ('/sys/fs/cgroup/' + p for p in places):
        if os.path.exists(place):
            return open(place).read().strip()
routes = open('/proc/net/route').read().strip().splitlines()[1:]
print('network', not routes)
try:
    socket.create_connection(('1.1.1.1', 53), 2); print('outbound', False)
except OSError:
    print('outbound', True)
print('memory', limit('memory.max', 'memory/memory.limit_in_bytes') == str(768 * 1024 * 1024))
print('pids', limit('pids.max', 'pids/pids.max') == '256')
print('secrets', not any('TOKEN' in k or 'API_KEY' in k for k in os.environ))
print('socket', not os.path.exists('/var/run/docker.sock'))
"""


def probe_sandbox() -> list[Check]:
    output = docker("run", "--rm", *LIMITS, PROBE_IMAGE, "python", "-c", SANDBOX_SCRIPT, timeout=180)
    results = dict(line.split() for line in output.stdout.decode().splitlines())
    expected = ("network", "outbound", "memory", "pids", "secrets", "socket")
    return [Check(f"sandbox {name}", results.get(name) == "True") for name in expected]
