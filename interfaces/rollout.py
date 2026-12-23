"""Records of agent attempts: the verdict, the replay and the manifest that ties them to a task version."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from interfaces.environment import Action, Status
from interfaces.serialization import JsonObject

ROLLOUT_SCHEMA = "cge-rollout/1"
REPLAY_SCHEMA = "cge-replay/1"
VERDICT_SCHEMA = "cge-verdict/1"

# The only harness there was before records named one.
CLAUDE_HARNESS = "claude-agent-sdk"

type RunStatus = Literal["completed", "timeout", "infra_error"]


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    passed: bool
    detail: str = ""

    def to_json(self) -> JsonObject:
        return {"name": self.name, "passed": self.passed, "detail": self.detail}


@dataclass(frozen=True, slots=True)
class Verdict:
    """`passed` is the headline. `reward` is 0 to 1 and may give partial credit.

    In a competitive task `passed` means only that a complete, legal match was played. `winner` is then the
    winning player, counted from 0 as in `Action.player`, or None for a draw.
    """

    passed: bool
    reward: float
    summary: str
    checks: tuple[Check, ...] = ()
    metrics: JsonObject = field(default_factory=dict)
    winner: int | None = None

    def __post_init__(self) -> None:
        if not 0.0 <= self.reward <= 1.0:
            raise ValueError(f"reward must be between 0 and 1, got {self.reward}")
        if self.winner is not None and (type(self.winner) is not int or self.winner < 0):
            raise ValueError(f"winner must be a player number from 0, got {self.winner!r}")
        if self.winner is not None and not self.passed:
            raise ValueError("a match that does not count cannot have a winner")

    def to_json(self) -> JsonObject:
        return {
            "schema": VERDICT_SCHEMA,
            "passed": self.passed,
            "reward": self.reward,
            "summary": self.summary,
            "checks": [c.to_json() for c in self.checks],
            "metrics": self.metrics,
            "winner": self.winner,
        }

    @classmethod
    def from_json(cls, data: JsonObject) -> Verdict:
        if data.get("schema") != VERDICT_SCHEMA:
            raise ValueError(f"expected schema {VERDICT_SCHEMA}, got {data.get('schema')!r}")
        if not isinstance(data["passed"], bool):
            raise TypeError("verdict.passed must be true or false")
        checks = tuple(
            Check(str(c["name"]), bool(c["passed"]), str(c.get("detail", ""))) for c in data["checks"]
        )
        return cls(
            data["passed"],
            float(data["reward"]),
            str(data["summary"]),
            checks,
            dict(data["metrics"]),
            data.get("winner"),
        )


@dataclass(frozen=True, slots=True)
class ReplayStep:
    """The state is stored after every action, so a viewer needs no game logic."""

    action: Action
    state: JsonObject
    message: str = ""

    def to_json(self) -> JsonObject:
        return {"action": self.action.to_json(), "state": self.state, "message": self.message}


@dataclass(frozen=True, slots=True)
class Replay:
    environment: str
    environment_version: str
    initial_state: JsonObject
    steps: tuple[ReplayStep, ...]
    outcome: Status
    meta: JsonObject = field(default_factory=dict)

    def to_json(self) -> JsonObject:
        return {
            "schema": REPLAY_SCHEMA,
            "environment": self.environment,
            "environment_version": self.environment_version,
            "initial_state": self.initial_state,
            "steps": [s.to_json() for s in self.steps],
            "outcome": self.outcome.value,
            "meta": self.meta,
        }

    @classmethod
    def from_json(cls, data: JsonObject) -> Replay:
        if data.get("schema") != REPLAY_SCHEMA:
            raise ValueError(f"expected schema {REPLAY_SCHEMA}, got {data.get('schema')!r}")
        steps = tuple(
            ReplayStep(Action.from_json(s["action"]), dict(s["state"]), str(s.get("message", "")))
            for s in data["steps"]
        )
        return cls(
            str(data["environment"]),
            str(data["environment_version"]),
            dict(data["initial_state"]),
            steps,
            Status(data["outcome"]),
            dict(data.get("meta", {})),
        )


@dataclass(frozen=True, slots=True)
class AgentUsage:
    turns: int
    tool_calls: int
    input_tokens: int
    output_tokens: int

    def to_json(self) -> JsonObject:
        return {
            "turns": self.turns,
            "tool_calls": self.tool_calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }


@dataclass(frozen=True, slots=True)
class PlayerModel:
    """Who sat in one seat, and the harness that ran the model.

    `requested` is the exact name asked for, when `model` had to be changed to work as a folder name. `server`
    says who answered, when the harness can talk to more than one.
    """

    model: str
    effort: str = "default"
    harness: str = CLAUDE_HARNESS
    requested: str | None = None
    server: str | None = None

    def to_json(self) -> JsonObject:
        return {
            "model": self.model,
            "effort": self.effort,
            "harness": self.harness,
            "requested": self.requested,
            "server": self.server,
        }

    @classmethod
    def from_json(cls, data: JsonObject) -> PlayerModel:
        requested, server = data.get("requested"), data.get("server")
        return cls(
            str(data["model"]),
            str(data["effort"]),
            str(data.get("harness", CLAUDE_HARNESS)),
            None if requested is None else str(requested),
            None if server is None else str(server),
        )


@dataclass(frozen=True, slots=True)
class RolloutRecord:
    """`model` names the rollout folder: one model, or a match-up such as `a_vs_b` with player 1 first."""

    run_id: str
    task: str
    task_version: str
    task_hash: str
    environment_version: str
    model: str
    effort: str
    started_at: str
    duration_sec: float
    status: RunStatus
    verdict: Verdict
    agents: tuple[AgentUsage, ...]
    final_messages: tuple[str, ...]
    has_replay: bool
    # The task version that first graded this attempt, if a grader fix changed the verdict's basis since.
    regraded_from: str | None = None
    # One per seat, player 1 first. Empty in records from before players could differ: everyone was `model`.
    players: tuple[PlayerModel, ...] = ()
    # What ran the models. Results from different harnesses are never added up.
    harness: str = CLAUDE_HARNESS

    def to_json(self) -> JsonObject:
        return {
            "schema": ROLLOUT_SCHEMA,
            "run_id": self.run_id,
            "task": self.task,
            "task_version": self.task_version,
            "task_hash": self.task_hash,
            "environment_version": self.environment_version,
            "model": self.model,
            "effort": self.effort,
            "started_at": self.started_at,
            "duration_sec": self.duration_sec,
            "status": self.status,
            "verdict": self.verdict.to_json(),
            "agents": [a.to_json() for a in self.agents],
            "final_messages": list(self.final_messages),
            "has_replay": self.has_replay,
            "regraded_from": self.regraded_from,
            "players": [p.to_json() for p in self.players],
            "harness": self.harness,
        }
