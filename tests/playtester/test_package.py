"""What the wheel holds, and what the package says about itself."""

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


def _project() -> dict:
    return tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("dist")
    done = subprocess.run(["uv", "build", str(REPO), "-o", str(out)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return next(out.glob("*.whl"))


def test_the_wheel_holds_every_file_of_the_package_and_nothing_else(wheel: Path) -> None:
    listed = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "playtester"]
    tracked = subprocess.run(listed, cwd=REPO, capture_output=True, check=True, text=True).stdout.split("\0")
    expected = {name for name in tracked if name and (REPO / name).is_file()}
    names = {name for name in zipfile.ZipFile(wheel).namelist() if ".dist-info/" not in name}
    assert names == expected


def test_the_wheel_is_small(wheel: Path) -> None:
    assert wheel.stat().st_size < MOST_BYTES


def test_the_page_on_pypi_is_right_outside_the_repository(wheel: Path) -> None:
    """A published page can never be corrected, only followed by another version."""
    files = zipfile.ZipFile(wheel)
    [metadata] = [name for name in files.namelist() if name.endswith(".dist-info/METADATA")]
    page = files.read(metadata).decode("utf-8")
    links = re.findall(r'\]\(([^)\s]+)\)|src="([^"]+)"', page)
    assert len(links) > 10
    assert [link for pair in links for link in pair if link and not link.startswith(("https://", "#"))] == []
    ours = (
        r"https://(?:github\.com|raw\.githubusercontent\.com)/playGlutamate/\w+/(?:blob/)?main/([^)\"#\s]+)"
    )
    assert [path for path in re.findall(ours, page) if not (REPO / path).is_file()] == []
    assert f'uv tool install "{NAME}[claude]"' in page
    assert "git+https" not in page
    assert "not on PyPI" not in page


def test_the_package_never_needs_the_rest_of_the_repository() -> None:
    guilty = [f for f in PACKAGE.rglob("*.py") if FOREIGN.search(f.read_text(encoding="utf-8"))]
    assert guilty == []


def test_the_extra_all_brings_every_other_one() -> None:
    extras = _project()["optional-dependencies"]
    others = ",".join(name for name in extras if name != "all")
    assert extras["all"] == [f"{NAME}[{others}]"]
    assert _project()["name"] == NAME


def test_there_is_one_package() -> None:
    """A second pyproject.toml would say the same things twice, and one day something else."""
    listed = subprocess.run(["git", "ls-files", "*pyproject.toml"], cwd=REPO, capture_output=True, text=True)
    ours = [name for name in listed.stdout.split() if name.startswith(("playtester/", "core/", "pyproject"))]
    assert ours == ["pyproject.toml"]
    # Installers would run a file of that name as a build script, and then advise a package that is not ours.
    assert not (PACKAGE / "setup.py").exists() and not (PACKAGE / "setup.cfg").exists()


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
