"""Nothing that a page tells a stranger to type may be wrong: commands, settings and Python names."""

import ast
import inspect
import re
import shlex
from pathlib import Path

import pytest

import playtester
from playtester.cli import build_parser
from playtester.install import ADDRESS, NAME, package
from playtester.scheduler import read_plan
from playtester.settings import load_settings

PACKAGE = Path(playtester.__file__).parent
README = PACKAGE / "README.md"
WORKFLOW = PACKAGE / "templates" / "github-workflow.yml"
AGENTS = PACKAGE / "templates" / "agents.md"
SKILL = PACKAGE / "templates" / "skill.md"
FUN = PACKAGE.parent / "docs" / "is-it-fun.md"
PAGES = [README, WORKFLOW, AGENTS, SKILL, FUN, *sorted(PACKAGE.glob("adapters/*/README.md"))]
COMMAND = re.compile(r"(?:^|`|run: |(?<!!)-- )(playtester(?: [^`#\n]*)?)", re.MULTILINE)


def _commands(page: Path) -> list[str]:
    return sorted(
        {found.strip() for found in COMMAND.findall(page.read_text(encoding="utf-8"))} - {"playtester"}
    )


def _blocks(page: Path, language: str) -> list[str]:
    return re.findall(
        rf"^```{language}\n(.*?)^```", page.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL
    )


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(PACKAGE.parent)))
def test_every_command_on_a_page_exists(page: Path) -> None:
    for command in _commands(page):
        try:
            build_parser().parse_args(shlex.split(command)[1:])
        except SystemExit as stop:
            assert stop.code == 0, f"{page.name} says `{command}`, which is not a command"


def test_the_pages_do_name_commands() -> None:
    """Else the test above could pass by finding nothing."""
    assert len(_commands(README)) >= 10
    assert any("--agent random" in command for command in _commands(WORKFLOW))


def test_the_settings_on_the_first_page_are_valid(tmp_path: Path) -> None:
    blocks = [block for block in _blocks(README, "toml") if "[[playtest]]" not in block]
    assert len(blocks) >= 2
    for block in blocks:
        (tmp_path / "playtester.toml").write_text(block, encoding="utf-8")
        load_settings(tmp_path / "playtester.toml")


def test_the_plans_on_the_first_page_use_real_words(tmp_path: Path) -> None:
    plans = [block for block in _blocks(README, "toml") if "[[playtest]]" in block]
    assert len(plans) == 2
    for text in plans:
        (tmp_path / "plan.toml").write_text(text, encoding="utf-8")
        playtests, words = read_plan(tmp_path / "plan.toml")
        assert playtests
        # The gates of a plan are in each of its playtests.
        assert set(words) - {"gates"} <= set(inspect.signature(playtester.schedule).parameters)


def test_the_class_for_two_on_the_first_page_can_be_played(tmp_path: Path) -> None:
    [block] = [b for b in _blocks(README, "python") if b.startswith("class Nim")]
    names: dict = {}
    exec(block, names)
    playtest = playtester.Playtest(names["Nim"], mode="multi", agents="random", max_actions=30)
    [result] = playtester.schedule([playtest], folder=tmp_path)
    assert result.ok, result.error or result.problems
    assert result.status == "won"


def test_the_python_on_the_first_page_uses_real_names() -> None:
    used = {
        node.attr
        for block in _blocks(README, "python")
        for node in ast.walk(ast.parse(block))
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "playtester"
    }
    assert used
    assert {name for name in used if not hasattr(playtester, name)} == set()


# What follows a command that installs or runs a package: options, then the package, in quotes or not.
INSTALLS = re.compile(
    r"(?:pip install|pipx install|pipx run|uvx|uv add|uv tool install|uv tool run|--with|--from)\b"
    r"(?:[ ]--?[\w-]+(?:[ ][\d.]+)?)*[ ]+(\"[^\"\n]*\"?|[^\s`\"]+)([^\s`]*)"
)
FRONT = (PACKAGE.parent / "README.md", PACKAGE.parent / "docs" / "bring-your-game.md")
WRITTEN = {".md", ".py", ".toml", ".yml", ".html", ".txt", ".cs", ".gd"}


def _wrong(text: str) -> list[str]:
    """What is installed by a name that is not ours, or not yet, or cannot be typed as it stands."""
    wrong = []
    for named, rest in INSTALLS.findall(text.replace("${extra:-}", "")):
        if "{" in named or ("playtester" not in named and NAME not in named):
            continue
        bare = re.sub(r"\[[a-z,]+\]", "", named.strip('"'), count=1)
        right = f"{NAME} @ {ADDRESS}" if ADDRESS else NAME
        if bare != right or rest.strip(".,;:)"):
            wrong.append(named + rest)
    return wrong


def test_every_install_command_names_the_right_place() -> None:
    texts = [f for f in PACKAGE.rglob("*") if f.suffix in WRITTEN]
    texts += [page for page in FRONT if page.is_file()]
    found = {str(f): _wrong(f.read_text(encoding="utf-8")) for f in texts}
    assert {name: lines for name, lines in found.items() if lines} == {}


def test_a_wrong_install_command_would_be_found() -> None:
    for text in (
        'uv tool install "playtester[claude]"',
        "pip install playtester",
        "uv add --dev playtester",
        "uvx playtester",
        # A search and replace once left this in a text that agents follow.
        f'uv tool install "playtester @ {ADDRESS}"[claude] @ {ADDRESS}"',
        f'pip install "playtester @ {ADDRESS}"',
    ):
        assert _wrong(text), text
    assert bool(_wrong(f"pip install {NAME}")) is bool(ADDRESS)
    for text in (f"uv tool install {package('claude')}", f"uvx --from {package()} playtester run"):
        assert _wrong(text) == []


def test_links_on_the_first_page_lead_somewhere() -> None:
    links = re.findall(r"\]\((?!http)([^)#]+)", README.read_text(encoding="utf-8"))
    assert [link for link in links if not (PACKAGE / link).exists()] == []


def test_the_workflow_keeps_keys_away_from_strangers() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request_target" not in text.replace("never `pull_request_target`", "")
    assert re.search(r"^permissions: \{\}$", text, re.MULTILINE)
    assert all(re.search(r"@[0-9a-f]{40} # v", line) for line in text.splitlines() if "uses:" in line)


def test_the_text_for_coding_agents_can_be_replaced_later() -> None:
    lines = AGENTS.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("<!-- playtester: start")
    assert lines[-1] == "<!-- playtester: end -->"
