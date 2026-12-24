"""What the wheel holds, and that its own pyproject.toml and the repository's agree."""

import re
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

import playtester
from playtester.install import NAME

REPO = Path(__file__).parents[2]
PACKAGE = REPO / "playtester"
FOREIGN = re.compile(r"^\s*(?:from|import)\s+(core|interfaces|playtest_environments)\b", re.MULTILINE)
MOST_BYTES = 2_000_000


def _project(folder: Path) -> dict:
    return tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("dist")
    done = subprocess.run(["uv", "build", str(PACKAGE), "-o", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return next(out.glob("*.whl"))


def test_the_wheel_holds_every_file_of_the_package_and_nothing_else(wheel: Path) -> None:
    listed = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "playtester"]
    tracked = subprocess.run(listed, cwd=REPO, capture_output=True, check=True, text=True).stdout.split("\0")
    expected = {name for name in tracked if name and (REPO / name).is_file()} - {"playtester/pyproject.toml"}
    names = {name for name in zipfile.ZipFile(wheel).namelist() if ".dist-info/" not in name}
    assert names == expected


def test_the_wheel_is_small(wheel: Path) -> None:
    assert wheel.stat().st_size < MOST_BYTES


def test_the_package_never_needs_the_rest_of_the_repository() -> None:
    guilty = [f for f in PACKAGE.rglob("*.py") if FOREIGN.search(f.read_text(encoding="utf-8"))]
    assert guilty == []


def test_the_repository_installs_what_the_extras_need() -> None:
    """A new extra must also go into the root pyproject.toml, or its code is not tested here."""
    extras = _project(PACKAGE)["optional-dependencies"]
    needed = {need for name, needs in extras.items() if name != "all" for need in needs}
    assert set(_project(REPO)["optional-dependencies"]["playtester"]) == needed
    others = ",".join(name for name in extras if name != "all")
    assert extras["all"] == [f"{NAME}[{others}]"]
    assert _project(PACKAGE)["name"] == NAME


def test_type_checkers_know_every_name_that_the_package_offers() -> None:
    text = (PACKAGE / "__init__.py").read_text(encoding="utf-8")
    typed = {name: module for module, name in re.findall(r"^    from (\S+) import (\w+) as \2$", text, re.M)}
    assert typed == playtester._OFFERED
    for name in typed:
        assert getattr(playtester, name) is not None


def test_a_star_import_brings_every_name() -> None:
    names: dict = {}
    exec("from playtester import *", names)
    assert {"schedule", "Playtest", "run", "open_game"} <= set(names)


def test_the_licence_is_the_same() -> None:
    assert (PACKAGE / "LICENSE").read_bytes() == (REPO / "LICENSE").read_bytes()


def test_every_command_explains_itself() -> None:
    names = [f.stem for f in (PACKAGE / "commands").glob("*.py") if not f.stem.startswith("_")]
    assert {"init", "doctor", "play", "run", "mcp", "report", "conformance"} <= set(names)
    listing = subprocess.run([sys.executable, "-m", "playtester"], cwd=REPO, capture_output=True, text=True)
    assert listing.returncode == 0, listing.stderr
    for name in names:
        assert re.search(rf"^    {name}\s+\S", listing.stdout, re.MULTILINE), name
        command = [sys.executable, "-m", "playtester", name, "--help"]
        assert subprocess.run(command, cwd=REPO, capture_output=True).returncode == 0, name
