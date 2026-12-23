"""Every link between our own pages leads somewhere, and docs/README.md lists every page beside it."""

import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from core.tasks import REPO

LINK = re.compile(r"\]\(<?([^)\s>]+)>?\)|(?:src|href|srcset)=\"([^\"\s]+)\"")
CODE = re.compile(r"^(```+).*?^\1|`[^`\n]*`", re.MULTILINE | re.DOTALL)
OUTSIDE = re.compile(r"[a-z][a-z+.-]*:|//")


def pages():
    """Markdown that git knows or is about to. Agents wrote what is in rollouts, so that stays as it was."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"]
    names = subprocess.run(command, cwd=REPO, capture_output=True, text=True, check=True).stdout.splitlines()
    return [n for n in names if "/rollouts/" not in n and "/task/" not in n and (REPO / n).is_file()]


def text(page: Path) -> str:
    return CODE.sub(lambda code: code[0] if code[0].count("\n") == 0 else "", page.read_text("utf-8"))


def anchors(page: Path) -> set[str]:
    """The names GitHub gives to headings: a second one with the same words gets `-1`."""
    found: dict[str, int] = {}
    names = set(re.findall(r"\b(?:id|name)=\"([^\"]+)\"", text(page)))
    for heading in re.findall(r"^#{1,6} +(.+?)\s*#*$", text(page), re.MULTILINE):
        words = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading).lower()
        name = re.sub(r"[^\w\- ]", "", words).replace(" ", "-")
        names.add(f"{name}-{found[name]}" if name in found else name)
        found[name] = found.get(name, 0) + 1
    return names


def broken(page: Path) -> list[str]:
    problems = []
    for groups in LINK.findall(text(page)):
        link = groups[0] or groups[1]
        if OUTSIDE.match(link):
            continue
        path, _, anchor = unquote(link).partition("#")
        target = (page.parent / path).resolve() if path else page
        is_missing = not target.exists()
        if is_missing or (anchor and target.suffix == ".md" and anchor not in anchors(target)):
            problems.append(link)
    return problems


@pytest.mark.parametrize("name", pages())
def test_links_lead_somewhere(name):
    assert broken(REPO / name) == []


def test_a_broken_link_is_found(tmp_path):
    page = tmp_path / "page.md"
    page.write_text(
        "# Two words\n[a](#two-words) [b](#gone) [c](gone.md) [d](https://example.com) ![e](<gone.png>)\n"
        '<img src="gone.svg">\n```\n[f](in-code.md)\n```\n',
        encoding="utf-8",
    )
    assert broken(page) == ["#gone", "gone.md", "gone.png", "gone.svg"]


def test_the_index_lists_every_page():
    listed = set(re.findall(r"\]\(([\w-]+\.md)\)", text(REPO / "docs" / "README.md")))
    pages = {page.name for page in (REPO / "docs").glob("*.md")} - {"README.md"}
    assert listed == pages, "add a line for each page to the table in docs/README.md"
