"""Every link between our own pages leads somewhere, and docs/README.md lists every page beside it."""

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from core.tasks import REPO

TITLE = r"(?:\s+(?:\"[^\"]*\"|'[^']*'))?"
LINKS = (
    re.compile(rf"\]\(\s*(?:<([^>\n]+)>|([^)\s<]+)){TITLE}\s*\)"),
    re.compile(r"^ {0,3}\[[^\]^][^\]]*\]:\s*(?:<([^>\n]+)>|(\S+))", re.MULTILINE),
    re.compile(r"\b(?:src|href|srcset)=(?:\"([^\"\s]+)[^\"]*\"|'([^'\s]+)[^']*')"),
)
FENCE = re.compile(r"^[ \t>]*(`{3,}|~{3,}).*?^[ \t>]*\1", re.MULTILINE | re.DOTALL)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
INLINE_CODE = re.compile(r"(`+)(?!`)[^\n]*?(?<!`)\1(?!`)")
OUTSIDE = re.compile(r"[a-z][a-z+.-]*:|//")


def pages() -> list[str]:
    """Markdown that git knows or is about to. Agents wrote what is in rollouts, so that stays as it was."""
    if shutil.which("git") is None or not (REPO / ".git").exists():
        return []
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.md"]
    names = subprocess.run(command, cwd=REPO, capture_output=True, check=True).stdout.decode().split("\0")
    return [n for n in names if n and "/rollouts/" not in n and "/task/" not in n and (REPO / n).is_file()]


def prose(page: Path) -> str:
    return COMMENT.sub("", FENCE.sub("", page.read_text(encoding="utf-8")))


def anchors(page: Path) -> set[str]:
    """The names GitHub gives to headings: a second one with the same words gets `-1`."""
    found: dict[str, int] = {}
    names = set(re.findall(r"\b(?:id|name)=\"([^\"]+)\"", prose(page)))
    for heading in re.findall(r"^#{1,6} +(.+?)\s*#*$", prose(page), re.MULTILINE):
        words = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", heading).lower()
        name = re.sub(r"[^\w\- ]", "", words).replace(" ", "-")
        names.add(f"{name}-{found[name]}" if name in found else name)
        found[name] = found.get(name, 0) + 1
    return names


def links(page: Path) -> list[str]:
    text = INLINE_CODE.sub("", prose(page))
    return [first or second for pattern in LINKS for first, second in pattern.findall(text)]


def broken(page: Path, root: Path) -> list[str]:
    problems = []
    for link in links(page):
        if OUTSIDE.match(link):
            continue
        path, _, anchor = unquote(link).partition("#")
        base = root if path.startswith("/") else page.parent
        target = (base / path.lstrip("/")).resolve() if path else page
        # GitHub's own pages, such as ../../issues, are above the repository.
        if not target.is_relative_to(root.resolve()):
            continue
        is_missing = not target.exists()
        if is_missing or (anchor and target.suffix == ".md" and anchor not in anchors(target)):
            problems.append(link)
    return problems


@pytest.mark.parametrize("name", pages())
def test_links_lead_somewhere(name):
    assert broken(REPO / name, REPO) == []


@pytest.mark.parametrize(
    "text",
    [
        "[a](#two-words)",
        "[a](page.md 'A title')",
        "[a](/page.md)",
        "[a](../../issues/new)",
        "[a](https://example.com) <img src='https://example.com/a.png'>",
        "Write `[text](gone.md)` or ``[`text`](gone.md)``.",
        "```\n[a](gone.md)\n```",
        "- A list\n  ```\n  [a](gone.md)\n  ```",
        "~~~\n[a](gone.md)\n~~~",
        "<!-- [a](gone.md) -->",
    ],
)
def test_a_correct_page_raises_no_alarm(tmp_path, text):
    page = tmp_path / "page.md"
    page.write_text(f"# Two words\n\n{text}\n", encoding="utf-8")
    assert broken(page, tmp_path) == []


@pytest.mark.parametrize(
    ("text", "link"),
    [
        ("[a](#gone)", "#gone"),
        ("[a](page.md#gone)", "page.md#gone"),
        ("[a](gone.md)", "gone.md"),
        ("[a](/gone.md)", "/gone.md"),
        ('[a](gone.md "A title")', "gone.md"),
        ("![a](<go ne.png>)", "go ne.png"),
        ("[a][1]\n\n[1]: gone.md", "gone.md"),
        ('<img src="gone.svg">', "gone.svg"),
        ("<img src='gone.svg'>", "gone.svg"),
        ('<source srcset="gone.png 2x">', "gone.png"),
        ("Both `code` and [a](gone.md) and `more`.", "gone.md"),
        ("```\ncode\n```\n[a](gone.md)\n```\ncode\n```", "gone.md"),
    ],
)
def test_a_broken_link_is_found(tmp_path, text, link):
    page = tmp_path / "page.md"
    page.write_text(f"# Two words\n\n{text}\n", encoding="utf-8")
    assert broken(page, tmp_path) == [link]


def test_the_index_lists_every_page():
    listed = {link for link in links(REPO / "docs" / "README.md") if "/" not in link}
    pages = {page.name for page in (REPO / "docs").glob("*.md")} - {"README.md"}
    assert listed == pages, "add a line for each page to the table in docs/README.md"
