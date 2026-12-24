"""`playtester mcp`: Claude Code, Codex, Gemini CLI, Cursor or any other agent plays the game in this folder.

The agent starts this program itself and speaks the Model Context Protocol with it over standard input and
output. It plays under the same limits as every other player, and gets the same report at the end.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import dataclasses
import json
import os
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from playtester.agents import personas
from playtester.agents.confirm import Replays
from playtester.agents.interface import JsonObject, Reply, Tool, UsageError
from playtester.agents.record import Recorder
from playtester.agents.run import (
    Plan,
    check_ready,
    confirm,
    make_folder,
    open_with,
    plan_from,
    play_again,
    write_end,
    write_player,
    write_run,
)
from playtester.agents.session import (
    AGAIN,
    DURING,
    FEEL,
    FINISH_TOOL,
    LOOK,
    LOOK_BACK,
    NOTE_TOOL,
    OTHER,
    Limits,
    Session,
    feel_tool,
    own_tools,
    wrong_arguments,
)
from playtester.errors import PlaytesterError
from playtester.game import Game
from playtester.install import package

if TYPE_CHECKING:
    from mcp.server.lowlevel import Server

    from playtester.settings import Settings

START, ACT = "start_playtest", "act"
MOST_AT_ONCE = 10
WAIT_SEC = 45.0  # for the game to start, in one call. Some agents give up on a tool after a minute
INSTRUCTIONS = (
    f"Playtest the game of this repository. Call {START} first: it starts the game and says who you are "
    f"and what you can do. Then play with {ACT}, write notes at the moments that matter, and end with "
    f"{FINISH_TOOL.name}, which writes the report and says where it is."
)
FAIR_PLAY = (
    "Play fair: while you play, do not read the game's source, its files or old reports, since a player "
    "cannot. If you know the code already, say so in your summary."
)


def _start_tool() -> Tool:
    kinds = [f"{name} ({personas.find(name).title.partition(': ')[2]})" for name in personas.names()]
    return Tool(
        START,
        "Start the game and a new playtest. Call it before everything else. It costs nothing.",
        {
            "type": "object",
            "properties": {
                "player": {
                    "type": "string",
                    "description": f"The kind of player you are: {', '.join(kinds)}, or the path of a text "
                    "file that describes one. Leave it out for what the maker has set",
                },
                "question": {
                    "type": "string",
                    "description": "The maker's own question, word for word. Leave it out if they asked none",
                },
                "seed": {"type": "integer", "minimum": 0, "description": "For the same game again"},
            },
        },
    )


def act_tool(scales: Sequence[str]) -> Tool:
    feel = feel_tool(scales).schema
    more = {
        "feel": {
            **feel,
            "description": "How it feels right now, before these actions. Saves a call of `feel`",
        }
    }
    schema = {**ACT_TOOL.schema, "properties": {**ACT_TOOL.schema["properties"], **(more if scales else {})}}
    return Tool(ACT, ACT_TOOL.description, schema)


ACT_TOOL = Tool(
    ACT,
    f"Play: do one action of the game, or up to {MOST_AT_ONCE} in a row. A row stops early if an action is "
    "refused, or if something ends or breaks. You see the game after the last one.",
    {
        "type": "object",
        "properties": {
            "actions": {
                "type": "array",
                "minItems": 1,
                "maxItems": MOST_AT_ONCE,
                "items": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}, "arguments": {"type": "object"}},
                    "required": ["name"],
                },
            }
        },
        "required": ["actions"],
    },
)
LOOK_TOOL = Tool(LOOK, "See the game as it is now, and change nothing. It costs no action.")
AGAIN_TOOL = Tool(AGAIN, "Start the game again from the beginning. It costs one action.")


@dataclass(frozen=True, slots=True)
class Outside:
    """An agent that somebody else runs. We know the name that it gave, and nothing of what it spends."""

    name: str
    kind: str = "outside"

    def play(self, session: Session) -> None:
        raise NotImplementedError("an outside agent plays by itself")


@dataclass(slots=True)
class Table:
    """Where the agent's calls arrive, one at a time. It can play several playtests, one after the other."""

    plan: Plan
    open_game: Callable[[], Game]
    agent: str = "mcp"
    wait: float = WAIT_SEC
    settings: Settings | None = None
    session: Session | None = None
    _starting: threading.Thread | None = None
    _problem: PlaytesterError | None = None
    _replays: Replays | None = None
    _asked: JsonObject = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def tools(self) -> list[Tool]:
        scales, when = self.plan.feelings, self.plan.feelings_when
        act = act_tool(scales if when == DURING else ())
        ours = own_tools(scales, when, taste=self.plan.taste)
        return [_start_tool(), act, LOOK_TOOL, AGAIN_TOOL, NOTE_TOOL, *ours]

    def call(self, name: str, arguments: JsonObject) -> Reply:
        """Never raises for anything that the agent, the game or the settings do."""
        with self._lock:
            try:
                spec = next((t for t in self.tools() if t.name == name), None)
                if spec is None:
                    raise UsageError(f"there is no tool {name!r}")
                # The session looks at the calls that go through to it.
                if name in (START, ACT) and (problem := wrong_arguments(spec.schema, arguments)):
                    raise UsageError(f"nothing was done: {problem}")
                if name == START:
                    return self._start(arguments)
                if self.session is None:
                    raise UsageError(f"no playtest is running. Call {START} first")
                if name == ACT:
                    if arguments.get("feel"):
                        felt = self.session.call(FEEL, arguments["feel"])
                        if felt.is_error:
                            return self._watch(felt)
                    return self._act(self.session, arguments["actions"])
                reply = self.session.call(name, arguments)
                last = name in (FINISH_TOOL.name, LOOK_BACK)
                return self._end() if last and self.session.over else self._watch(reply)
            except PlaytesterError as error:
                fix = f"\nHow to fix it: {error.fix}" if error.fix else ""
                return Reply(f"{error.message}{fix}", is_error=True)

    def close(self) -> None:
        """The agent has gone. What it did is still reported."""
        if self._starting is not None:
            self._starting.join(1)
        with self._lock:
            if self.session is not None:
                self.session.end("the agent left without a review")
                self._end()

    def _start(self, arguments: JsonObject) -> Reply:
        # A slow start may have ended since the agent was told to ask again. Then this call gets its result.
        if self.session is not None and self._starting is None:
            raise UsageError(f"a playtest is running already. Go on, or end it with {FINISH_TOOL.name}")
        if self._starting is None:
            self._asked, self._problem = arguments, None
            persona = personas.find(arguments.get("player") or self.plan.players[0], self.plan.root)
            self._starting = threading.Thread(target=self._open, args=(persona,), daemon=True)
            self._starting.start()
        self._starting.join(self.wait)
        if self._starting.is_alive():
            return Reply(
                f"The game is still starting, which can take minutes the first time. Call {START} again."
            )
        self._starting = None
        if self._problem is not None:
            raise self._problem
        assert self.session is not None
        return Reply(self._welcome(self.session), self.session.last.picture)

    def _open(self, persona: personas.Persona) -> None:
        plan = dataclasses.replace(self.plan, ask=self._asked.get("question") or self.plan.ask)
        seed = self._asked.get("seed", plan.seed)
        seed = int(seed) if seed is not None else int.from_bytes(os.urandom(3), "big")
        game = None
        try:
            if self.settings is not None:
                check_ready(self.settings)
            self._replays = Replays(self.open_game) if plan.replay else None
            game = self._replays.open() if self._replays is not None else self.open_game()
            recorder = Recorder(make_folder(plan))
            write_run(recorder, plan, game.info, seed, paid=False)
            limits = Limits(plan.max_actions, plan.max_minutes)
            opened = game
            session = Session(
                lambda: opened,
                recorder,
                f"1-{persona.name}",
                persona,
                limits,
                seed,
                plan.ask,
                plan.show_state,
                feelings=tuple(plan.feelings),
                feelings_every=plan.feelings_every,
                feelings_when=plan.feelings_when,
                take_pictures=plan.pictures,
                taste=plan.taste,
                reflect_every=plan.reflect_every,
                guarded=True,
                part=bool(plan.goal_name),
                goal=plan.goal,
            )
            write_player(recorder, session.player, persona, Outside(self.agent))
            session.start()
            self.session = session
        except Exception as error:  # noqa: BLE001 - the agent has to hear of it, or it waits forever
            if game is not None:
                game.close()
            unexpected = PlaytesterError(f"the game could not be started: {type(error).__name__}: {error}")
            self._problem = error if isinstance(error, PlaytesterError) else unexpected

    def _welcome(self, session: Session) -> str:
        ours = {t.name for t in self.tools()} | {OTHER}
        actions = [t for t in session.tools if t.name not in ours]
        lines = [f"- {t.name}: {t.description}\n  {json.dumps(t.schema)}" for t in actions]
        return (
            f"{session.prompt}\n\nThe game's actions, for the tool `{ACT}`, with the JSON Schema of their "
            "arguments:\n" + "\n".join(lines) + f"\n\n{FAIR_PLAY}"
        )

    def _act(self, session: Session, actions: list[Any]) -> Reply:
        said: list[str] = []
        reply = Reply("")
        for number, action in enumerate(actions[:MOST_AT_ONCE], 1):
            if not isinstance(action, dict) or not isinstance(action.get("name"), str):
                reply = Reply("Nothing was done: every action needs a name.", is_error=True)
            else:
                failures, status = len(session.failures), session.status
                reply = session.call(action["name"], action.get("arguments") or {})
            last = number == len(actions)
            stop = (
                reply.is_error or len(session.failures) > failures or session.status != status or session.over
            )
            if len(actions) > 1:
                # Only the last moment in full: the others in short, as somebody who plays quickly sees them.
                text = reply.text if last or stop else _news(reply.text)
                said.append(f"[{number}] {text}")
            if stop and not last:
                said.append(f"(Not done after that: {len(actions) - number}.)")
            if stop:
                if (
                    (reply.is_error or reply.refused)
                    and number > 1
                    and not session.over
                    and not session.closing
                ):
                    # A refusal shows nothing of the game, but the actions before it have changed it.
                    now = session.call(LOOK, {})
                    said.append(now.text)
                    reply = Reply(reply.text, now.picture)
                break
        return self._watch(Reply("\n".join(said) or reply.text, reply.picture, reply.is_error))

    def _watch(self, reply: Reply) -> Reply:
        """If the time is up for good, the report is written, whatever the agent does next."""
        if self.session is not None and self.session.over:
            end = self._end()
            return Reply(f"{reply.text}\n\n{end.text}", reply.picture, reply.is_error)
        return reply

    def _end(self) -> Reply:
        from playtester.report.write import write_report

        session, self.session = self.session, None
        assert session is not None
        can_seed = session.game is not None and "seed" in session.game.info.can
        session.close()
        write_end(session)
        folder = session.recorder.folder
        seed = session.seed if can_seed else None
        if self._replays is not None:
            play_again(self._replays, session.recorder, lambda _: None, session.stopping)
        confirm([session], self.open_game, seed, session.recorder, folder, lambda _: None, session.stopping)
        session.recorder.write("done", interrupted=False)
        report = write_report(folder)
        text = (folder / "report.md").read_text(encoding="utf-8")
        return Reply(
            f"The playtest has ended ({session.over}). The report is in {report.path / 'report.html'}, for a "
            f"person to open. This is its short form:\n\n{text}"
        )


def _news(text: str) -> str:
    """What happened, without the whole view of the game."""
    lines = text.splitlines()
    news = [line for line in lines if line.startswith(("* ", "[tester] Nothing"))]
    return " ".join(news) or "Done."


def server(table: Table) -> Server[object]:
    import mcp_types as types
    from mcp.server.lowlevel import Server

    from playtester import __version__

    # Without these, some agents ask a person to approve every single move.
    harmless = types.ToolAnnotations(destructive_hint=False, open_world_hint=False)

    async def list_tools(ctx: Any, params: object) -> types.ListToolsResult:
        found = [
            types.Tool(name=t.name, description=t.description, input_schema=t.schema, annotations=harmless)
            for t in table.tools()
        ]
        return types.ListToolsResult(tools=found)

    async def call(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        client = getattr(ctx.session.client_params, "client_info", None)
        if client is not None:
            table.agent = str(client.name)[:60] or table.agent
        reply = await asyncio.to_thread(table.call, params.name, dict(params.arguments or {}))
        content: list[types.ContentBlock] = [types.TextContent(type="text", text=reply.text)]
        if reply.picture is not None:
            data = base64.b64encode(reply.picture.data).decode()
            content.append(types.ImageContent(type="image", data=data, mime_type=reply.picture.media_type))
        return types.CallToolResult(content=content, is_error=reply.is_error)

    async def list_prompts(ctx: Any, params: object) -> types.ListPromptsResult:
        """Claude Code offers this as a command with a slash."""
        arguments = [
            types.PromptArgument(name="player", description=f"One of: {', '.join(personas.names())}"),
            types.PromptArgument(name="question", description="What you want to know"),
        ]
        what = "Play this repository's game and report what it was like"
        return types.ListPromptsResult(
            prompts=[types.Prompt(name="playtest", description=what, arguments=arguments)]
        )

    async def get_prompt(ctx: Any, params: types.GetPromptRequestParams) -> types.GetPromptResult:
        given = {k: v for k, v in (params.arguments or {}).items() if v}
        extra = f" Call {START} with {json.dumps(given)}." if given else ""
        text = types.TextContent(
            type="text",
            text=f"{INSTRUCTIONS}{extra} {FAIR_PLAY} Afterwards, tell me the most important findings.",
        )
        return types.GetPromptResult(messages=[types.PromptMessage(role="user", content=text)])

    return Server(
        "playtester", version=__version__, instructions=INSTRUCTIONS, on_list_tools=list_tools,
        on_call_tool=call, on_list_prompts=list_prompts, on_get_prompt=get_prompt,
    )  # fmt: skip


async def _serve(table: Table) -> None:
    from mcp.server.stdio import stdio_server

    app = server(table)
    try:
        async with stdio_server() as (read, write):
            await app.run(read, write, app.create_initialization_options())
    finally:
        table.close()


def command(args: argparse.Namespace) -> int:
    try:
        import mcp_types  # noqa: F401 - comes with mcp 2.4 and later, and not with the older ones
    except ImportError:
        raise PlaytesterError(
            "`playtester mcp` needs one more package", f"pip install {package('mcp')}"
        ) from None
    from playtester.settings import load_settings

    settings, goal, name = load_settings(args.settings).for_goal(args.goal or "")
    given = {
        "max_actions": args.max_actions,
        "max_minutes": args.max_minutes,
        "goal": goal,
        "goal_name": name,
    }
    plan = plan_from(settings.agent, settings.root, given)
    plan.seed = settings.game.seed
    asyncio.run(_serve(Table(plan, open_with(settings), settings=settings)))
    return 0
