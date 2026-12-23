"""Early warnings. Environment probes check determinism; sandbox probes check that isolation still holds."""

from __future__ import annotations

import importlib
import json
import random
import sys
import time
import tomllib
from collections.abc import Sequence
from pathlib import Path

from core.containers import LIMITS, docker
from interfaces import Action, Check, GameEnvironment
from interfaces.serialization import JsonObject, canonical_json, content_hash

PROBE_IMAGE = "python:3.12-slim"
STEPS = 200
RESUME_SEC = 5.0
NOT_TRIED = "not tried: it can only work once the line above is ok"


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


def _play(environment: GameEnvironment, actions: list[Action], saved: list[str] | None = None) -> list[Seen]:
    """What each state looked like. `saved` also gets the states themselves, as a file would hold them."""
    environment.reset(seed=7)
    seen: list[Seen] = []
    for action in (None, *actions):
        if action is not None:
            environment.step(action)
        seen.append(_seen(environment))
        if saved is not None:
            saved.append(canonical_json(environment.state()))
    return seen


def _difference(expected: list[Seen], found: list[Seen], hint: str) -> str:
    """Where two games first part, which is usually enough to find out why."""
    for number, (one, other) in enumerate(zip(expected, found, strict=True)):
        if one != other:
            fields = sorted(name for name in one.keys() | other.keys() if one.get(name) != other.get(name))
            after = "1 action" if number == 1 else f"{number} actions"
            return f"{', '.join(map(repr, fields))} differs after {after}. {hint}"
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


def _resume(environment: GameEnvironment, state: str, actions: Sequence[Action]) -> list[Seen]:
    """Load a state into a game that was somewhere else, and play on."""
    environment.reset(seed=1)
    environment.load_state(json.loads(state))
    seen = [_seen(environment)]
    for action in actions:
        environment.step(action)
        seen.append(_seen(environment))
    return seen


def _probe(directory: Path, options: JsonObject, choices: Sequence[JsonObject]) -> list[Check]:
    first, second = load_environment(directory, options), load_environment(directory, options)
    rng = random.Random(7)
    possible = [Action.from_json(c) for c in choices] or [Action(n) for n in first.action_names()]
    actions = [rng.choice(possible) for _ in range(STEPS)]
    saved: list[str] = []
    original = _play(first, actions, saved)
    hint = "Take all chance from the seed, and never look at the clock"
    same, resumes = "same actions give the same states", "a saved state resumes exactly"
    if problem := _difference(original, _play(second, actions), hint):
        return [Check(same, passed=False, detail=problem), Check(resumes, passed=False, detail=NOT_TRIED)]
    return [Check(same, passed=True), _probe_resuming(resumes, second, actions, original, saved)]


def _probe_resuming(
    name: str, environment: GameEnvironment, actions: list[Action], original: list[Seen], saved: list[str]
) -> Check:
    """Once from the middle to the end, then briefly from every state, in case something is forgotten there.

    A slow game gets as many of these as fit in the time, spread over the whole game.
    """
    hint = "Everything that the game remembers has to be in state() and load_state()"
    middle = STEPS // 2
    others = [n for n in range(STEPS) if n != middle]
    random.Random(7).shuffle(others)
    deadline = time.monotonic() + RESUME_SEC
    for start in (middle, *others):
        if start != middle and time.monotonic() > deadline:
            break
        end = STEPS if start == middle else min(start + 2, STEPS)
        found = _resume(environment, saved[start], actions[start:end])
        if problem := _difference(original[start : end + 1], found, hint):
            return Check(name, passed=False, detail=f"Saved after {start} actions and loaded: {problem}")
    return Check(name, passed=True)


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
