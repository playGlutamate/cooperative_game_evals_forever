"""Nothing that a page tells a stranger to type may be wrong: commands, settings and Python names."""

import ast
import inspect
import re
import shlex
import tomllib
from pathlib import Path

import pytest

import playtester
from playtester.cli import build_parser
from playtester.install import ADDRESS, package
from playtester.settings import load_settings

PACKAGE = Path(playtester.__file__).parent
README = PACKAGE / "README.md"
WORKFLOW = PACKAGE / "templates" / "github-workflow.yml"
AGENTS = PACKAGE / "templates" / "agents.md"
PAGES = [README, WORKFLOW, AGENTS, *sorted(PACKAGE.glob("adapters/*/README.md"))]
COMMAND = re.compile(r"(?:^|`|run: |(?<!!)-- )(playtester(?: [^`#\n]*)?)", re.MULTILINE)


def _commands(page: Path) -> list[str]:
    return sorted(
        {found.strip() for found in COMMAND.findall(page.read_text(encoding="utf-8"))} - {"playtester"}
    )


def _blocks(page: Path, language: str) -> list[str]:
    return re.findall(
        rf"^```{language}\n(.*?)^```", page.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL
    )


@pytest.mark.parametrize("page", PAGES, ids=lambda page: str(page.relative_to(PACKAGE)))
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


def test_the_plan_on_the_first_page_uses_real_words() -> None:
    [plan] = [tomllib.loads(b) for b in _blocks(README, "toml") if "[[playtest]]" in b]
    for table in plan.pop("playtest"):
        playtester.Playtest(**table)
    assert set(plan) <= set(inspect.signature(playtester.schedule).parameters)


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


INSTALLS = re.compile(
    r"(?:pip install|pipx \w+|uvx|uv add|uv tool \w+|--with|--from)\b[^\n`]*?playtester(?![\w/-])[^\n]*"
)
WRITTEN = {".md", ".py", ".toml", ".yml", ".html", ".txt", ".cs", ".gd"}


def _wrong(text: str) -> list[str]:
    """Commands that install the name from PyPI, where it is not ours. Once it is, those with an address."""
    lines = [line for line in INSTALLS.findall(text) if "{package" not in line]
    return [line for line in lines if (ADDRESS not in line if ADDRESS else "git+" in line)]


def test_every_install_command_names_the_right_place() -> None:
    texts = [f for f in PACKAGE.rglob("*") if f.suffix in WRITTEN]
    found = {str(f.relative_to(PACKAGE)): _wrong(f.read_text(encoding="utf-8")) for f in texts}
    assert {name: lines for name, lines in found.items() if lines} == {}


def test_every_install_command_can_be_typed_as_it_stands() -> None:
    """A search and replace once left `...playtester"[claude] @ git+...` in a text that agents follow."""
    whole = re.compile(r"playtester(\[[a-z,]+\])? @ git\+https://[\w./-]+#subdirectory=playtester")
    for page in PACKAGE.rglob("*.md"):
        for quoted in re.findall(r'(?:install|add --dev) ("[^`\n]*)', page.read_text(encoding="utf-8")):
            if "playtester" in quoted:
                found = re.match(r'"([^"]*)"(?!\S*\[)', quoted)
                assert found and (whole.fullmatch(found[1]) or not ADDRESS), f"{page}: {quoted}"


def test_a_bare_name_would_be_found() -> None:
    for text in (
        'uv tool install "playtester[claude]"',
        "pip install playtester",
        "uv add --dev playtester",
        "uvx playtester",
    ):
        assert _wrong(text) == ([text] if ADDRESS else [])
    assert _wrong(f"uv tool install {package('claude')}") == []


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
