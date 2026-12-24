"""Which tasks a change can affect, so that a pull request need not check them all.

What `check` runs comes from two places: the harness, and the files that a task's Dockerfiles copy. So a
change to a copied file affects the tasks that copy it, and a change to anything that is not known to be
harmless affects every task. When in doubt this checks more, and main checks everything anyway.
"""

from __future__ import annotations

import posixpath
import subprocess
from collections.abc import Iterable, Sequence
from fnmatch import fnmatchcase
from pathlib import Path

from core import tasks
from core.errors import UsageError
from core.seal import sources
from core.tasks import Task

# No container and no part of `check` reads these. `quick` tests them in every pull request.
HARMLESS_FOLDERS = (
    "benchmarks/", "design/", "docs/", "taxonomy/", "tests/", ".devcontainer/", ".github/ISSUE_TEMPLATE/",
)  # fmt: skip
HARMLESS_FILES = (
    "LICENSE", "CITATION.cff", ".gitignore", ".github/pull_request_template.md",
    ".github/workflows/devcontainer.yml", ".github/workflows/site.yml",
)  # fmt: skip
# Parts of this program that show things and never take part in a check. A test makes sure of that.
SHOWING = (
    "browser",
    "cards",
    "chart",
    "clicks",
    "films",
    "gallery",
    "gallery_page",
    "ladder",
    "ladder_page",
    "listing",
    "page",
    "picks",
    "play",
    "records",
    "replay",
    "replay_viewer",
    "results",
    "site",
    "site_page",
    "training",
)


def changed_files(since: str) -> list[str]:
    """What differs from where this work left `since`, committed or not, with both names of a moved file."""

    def git(*arguments: str) -> str:
        done = subprocess.run(["git", *arguments], cwd=tasks.REPO, capture_output=True)
        if done.returncode != 0:
            raise UsageError(f"git {arguments[0]} failed: {done.stderr.decode(errors='replace').strip()}")
        return done.stdout.decode(errors="surrogateescape")

    base = git("merge-base", since, "HEAD").strip()
    different = git("diff", "--name-only", "--no-renames", "-z", base)
    new = git("ls-files", "--others", "--exclude-standard", "-z")
    return sorted({name for name in (different + new).split("\0") if name})


def _touches(source: str, file: str) -> bool:
    """Whether a Dockerfile that copies `source` may copy something else after `file` changed.

    Either `file` lies in what is copied, or the other way round: git names a submodule, or a folder that
    became a link, by the folder alone.
    """
    if "**" in source:
        return True
    pattern = posixpath.normpath(source.strip("/")).split("/")
    parts = file.split("/")
    return all(fnmatchcase(part, wanted) for part, wanted in zip(parts, pattern, strict=False))


def changed_attempts(changed: Iterable[str]) -> list[Path]:
    """The posted attempts that a change adds or edits."""
    # playtest_environments/<ab>/<owner>/<game>/derived_tasks/<task>/rollouts/<model>/<run>/<file>
    parts = [file.split("/") for file in changed if file.startswith("playtest_environments/")]
    names = {"/".join(p[:9]) for p in parts if len(p) > 9 and (p[4], p[6]) == ("derived_tasks", "rollouts")}
    root = tasks.ENVIRONMENTS.parent
    folders = {root / name for name in names if (root / name / "rollout.json").is_file()}
    # Git names a linked game by its folder alone, so any attempt in there may be new.
    linked = [root.joinpath(*p) for p in parts if root.joinpath(*p).is_dir()]
    folders |= {f.parent for link in linked for f in link.rglob("rollouts/*/*/rollout.json")}
    return sorted(folders)


def is_harmless(file: str) -> bool:
    is_page = "/" not in file and file.endswith(".md")
    return is_page or file in HARMLESS_FILES or file.startswith(HARMLESS_FOLDERS)


def reaches_every_task(file: str) -> bool:
    if file.startswith("playtest_environments/"):
        return False  # Only Dockerfiles bring these into a container.
    is_shown = any(file == f"core/{name}.py" or file.startswith(f"core/{name}/") for name in SHOWING)
    return not (is_shown or is_harmless(file))


def affected(changed: Iterable[str], among: Sequence[Task]) -> tuple[list[Task], str]:
    """The tasks to check, and why."""
    files = list(changed)
    if not files:
        return list(among), "every task, because no change was found"
    if wide := [file for file in files if reaches_every_task(file)]:
        return list(among), f"every task, because of {wide[0]}"
    chosen: list[Task] = []
    root = tasks.ENVIRONMENTS.parent
    for task in among:
        used = [task.directory.relative_to(root).as_posix()]
        used += [s for file in sorted(task.directory.rglob("Dockerfile")) for s in sources(file)]
        if any(_touches(source, file) for source in used for file in files):
            chosen.append(task)
    names = ", ".join(task.path.name for task in chosen) or "none"
    return chosen, f"{len(chosen)} of {len(among)} tasks can be affected by this change: {names}"
