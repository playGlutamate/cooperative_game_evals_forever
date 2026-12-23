"""What crosses the line between a model and a sandbox, and exactly how it is written down.

A session container speaks JSON lines on stdin and stdout. One `ToolCall` in, one `ToolResult` out.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from interfaces.serialization import JsonObject


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    input_schema: JsonObject

    def to_json(self) -> JsonObject:
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}

    @classmethod
    def from_json(cls, data: JsonObject) -> ToolSpec:
        return cls(str(data["name"]), str(data["description"]), dict(data["input_schema"]))


@dataclass(frozen=True, slots=True)
class ToolCall:
    tool: str
    arguments: JsonObject = field(default_factory=dict)
    player: int = 0

    def to_json(self) -> JsonObject:
        return {"tool": self.tool, "arguments": self.arguments, "player": self.player}

    @classmethod
    def from_json(cls, data: JsonObject) -> ToolCall:
        return cls(str(data["tool"]), dict(data.get("arguments", {})), int(data.get("player", 0)))


@dataclass(frozen=True, slots=True)
class TextContent:
    text: str

    def to_json(self) -> JsonObject:
        return {"type": "text", "text": self.text}


@dataclass(frozen=True, slots=True)
class ImageContent:
    data_base64: str
    mime_type: str = "image/png"

    def to_json(self) -> JsonObject:
        return {"type": "image", "data": self.data_base64, "mimeType": self.mime_type}


type Content = TextContent | ImageContent


def content_from_json(data: JsonObject) -> Content:
    match data["type"]:
        case "text":
            return TextContent(str(data["text"]))
        case "image":
            return ImageContent(str(data["data"]), str(data["mimeType"]))
        case other:
            raise ValueError(f"unknown content type {other!r}")


@dataclass(frozen=True, slots=True)
class ToolResult:
    """`wait` means "not this player's turn": the runner retries after another player acts.

    `follow_up` names a tool the runner calls next for the same player, joining both results.
    """

    content: tuple[Content, ...]
    is_error: bool = False
    wait: bool = False
    follow_up: str | None = None

    def to_json(self) -> JsonObject:
        return {
            "content": [c.to_json() for c in self.content],
            "is_error": self.is_error,
            "wait": self.wait,
            "follow_up": self.follow_up,
        }

    @classmethod
    def from_json(cls, data: JsonObject) -> ToolResult:
        follow_up = data.get("follow_up")
        return cls(
            content=tuple(content_from_json(c) for c in data["content"]),
            is_error=bool(data.get("is_error", False)),
            wait=bool(data.get("wait", False)),
            follow_up=None if follow_up is None else str(follow_up),
        )
