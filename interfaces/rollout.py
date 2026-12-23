"""Records of agent attempts: the verdict, the replay and the manifest that ties them to a task version."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from interfaces.environment import Action, Status
from interfaces.serialization import JsonObject

ROLLOUT_SCHEMA = "cge-rollout/1"
REPLAY_SCHEMA = "cge-replay/1"
VERDICT_SCHEMA = "cge-verdict/1"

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
    """`passed` is the headline. `reward` is 0 to 1 and may give partial credit."""

    passed: bool
    reward: float
    summary: str
    checks: tuple[Check, ...] = ()
    metrics: JsonObject = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.reward <= 1.0:
            raise ValueError(f"reward must be between 0 and 1, got {self.reward}")

    def to_json(self) -> JsonObject:
        return {
            "schema": VERDICT_SCHEMA,
            "passed": self.passed,
            "reward": self.reward,
            "summary": self.summary,
            "checks": [c.to_json() for c in self.checks],
            "metrics": self.metrics,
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
        return cls(data["passed"], float(data["reward"]), str(data["summary"]), checks, dict(data["metrics"]))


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
class RolloutRecord:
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
        }
