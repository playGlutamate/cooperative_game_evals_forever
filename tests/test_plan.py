"""Which CI jobs a pull request gets. A job that is left out wrongly would let a mistake into main."""

import re
import subprocess
import sys

import pytest

from core import tasks
from core.plan import BROWSER_PARTS, PORTABLE_GAMES, SLOW_GAME, SLOW_TASKS, Plan, make_plan
from core.tasks import REPO

HOME = "playtest_environments/pl/playglutamate"
CARROT, GBA = f"{HOME}/carrot_count_sheep_level_1", f"{HOME}/{SLOW_GAME}"
WORKFLOW = (REPO / ".github" / "workflows" / "ci.yml").read_text("utf-8")
EVERYTHING = Plan()
ONLY_PAGES = Plan(tests="tests", games=False, slow=False, tasks=False, systems=False, browser=False)


@pytest.mark.parametrize(
    "file",
    [
        ".github/workflows/ci.yml",
        "core/runner.py",
        "core/plan.py",
        "interfaces/rollout.py",
        "pyproject.toml",
        "uv.lock",
        ".dockerignore",
        "never/seen.before",
        # Git names a submodule by its folder, and a game that was deleted has no tests left to run.
        "playtest_environments/ab/someone/gone/environment/env.py",
        "playtest_environments/ab",
    ],
)
def test_in_doubt_everything_runs(file):
    plan = make_plan(["README.md", file])
    assert (plan.tests, plan.games, plan.systems) == ("", True, True)
    assert file.startswith("playtest_environments/") or plan == EVERYTHING


def test_no_change_and_no_commit_run_everything():
    assert make_plan([]) == Plan() == EVERYTHING
    done = subprocess.run(
        [sys.executable, "-m", "core.plan"], cwd=REPO, capture_output=True, text=True, check=True
    )
    assert done.stdout.splitlines() == [
        "tests=",
        "games=true",
        "slow=true",
        "tasks=true",
        "systems=true",
        "browser=true",
    ]


@pytest.mark.parametrize(
    "file", ["README.md", "docs/media/a.gif", "docs/research.md", "design/brand/make.py"]
)
def test_pages_and_pictures_run_only_the_shared_tests(file):
    assert make_plan([file]) == ONLY_PAGES


def test_a_game_runs_its_own_tests_and_the_tasks_that_copy_the_file():
    plan = make_plan([f"{HOME}/neapholm/environment/neapholm/engine.py"])
    assert plan == Plan(
        tests=f"tests {HOME}/neapholm", games=True, slow=False, tasks=True, systems=False, browser=False
    )
    page = make_plan([f"{HOME}/neapholm/environment/web/game.js"])
    assert page == Plan(
        tests=f"tests {HOME}/neapholm", games=True, slow=False, tasks=False, systems=False, browser=False
    )


def test_a_game_that_uses_files_of_another_is_tested_with_it():
    plan = make_plan([f"{GBA}/environment/emulator/gba_host.c"])
    assert plan.tests == f"tests {CARROT} {GBA}"
    assert plan.slow
    assert plan.tasks


@pytest.mark.parametrize("game", PORTABLE_GAMES)
def test_games_that_other_systems_play_run_there(game):
    assert (REPO / HOME / game).is_dir()
    assert game.partition("_")[0] in WORKFLOW
    assert make_plan([f"{HOME}/{game}/environment/README.md"]).systems


def test_what_only_shows_things_is_tested_everywhere_but_checks_no_task():
    assert make_plan(["core/gallery.py"]) == Plan(
        tests="", games=True, slow=False, tasks=False, systems=True, browser=False
    )


def test_the_battle_is_built_for_the_browser_only_when_a_part_of_it_changes():
    assert all((REPO / part).is_dir() for part in BROWSER_PARTS)
    for file in ("browser/build.sh", "environment/emulator/gba_host.c", "environment/web/game.js"):
        assert make_plan([f"{GBA}/{file}"]).browser
    assert not make_plan([f"{GBA}/derived_tasks/speedrun/README.md", f"{CARROT}/page/web/game.js"]).browser


def test_the_slow_grader_tests_do_not_use_the_parts_that_only_show_things():
    """They are left out of `quick`, so nothing would run them after a change to one of those."""
    folder = REPO / GBA / "derived_tasks" / "patch_turbosmak"
    used = "\n".join(
        f.read_text("utf-8") for f in [*folder.rglob("*.py"), REPO / GBA / "environment/tests/conftest.py"]
    )
    assert not re.search(r"^\s*(?:from|import) core\b", used, re.MULTILINE)
    assert {t.path.name for t in tasks.all_tasks()} >= set(SLOW_TASKS)


def test_every_real_file_of_a_game_runs_the_tests_of_that_game():
    names = subprocess.run(
        ["git", "ls-files", "-z", HOME], cwd=REPO, capture_output=True, text=True, check=True
    )
    one_per_folder = {name.rpartition("/")[0]: name for name in names.stdout.split("\0") if name}
    games = {name.split("/")[3] for name in one_per_folder.values()}
    for game in games:
        plan = make_plan([n for n in one_per_folder.values() if n.split("/")[3] == game])
        assert f"{HOME}/{game}" in plan.tests.split()
        assert plan.games


def test_the_workflow_asks_for_what_the_plan_says():
    used = set(re.findall(r"needs\.plan\.outputs\.(\w+)", WORKFLOW))
    offered = set(re.findall(r"steps\.plan\.outputs\.(\w+)", WORKFLOW))
    assert used == offered == set(Plan.__dataclass_fields__)


def test_a_linked_game_is_fetched_where_it_is_checked():
    """Without its files, the plan would find no task in it, and the other two jobs nothing to test."""
    jobs = dict(re.findall(r"^  ([a-z-]+):\n((?:    .*\n|\s*\n|  #.*\n)+)", WORKFLOW, re.MULTILINE))
    for name in ("plan", "quick", "tasks"):
        assert ".github/fetch_linked_games.sh" in jobs[name] and "fetch-depth: 2" in jobs[name], name


def test_the_site_checks_no_task():
    for file in ("core/site.py", "core/site_page/shim.js", "core/browser.py", ".github/workflows/site.yml"):
        plan = make_plan([file])
        assert not (plan.tasks or plan.slow or plan.browser), file
