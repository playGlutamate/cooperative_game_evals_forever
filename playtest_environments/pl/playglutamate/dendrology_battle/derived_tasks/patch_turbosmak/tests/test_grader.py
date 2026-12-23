"""The grader against our own patch, unusual ones and wrong ones.

A few battles each, to be quick. `GRADER_BATTLES=all` plays them all: about a minute for each ROM.
"""

import functools
import os
import shutil

import film
import mutants
import pytest
import verify
from battles import KNOCK_OUTS, SOLO, TOO_LATE, VERSUS, Battle
from conftest import ENVIRONMENT, REPO, TASK
from dendrology_battle.emulator import library_path
from patch import patch

pytestmark = pytest.mark.skipif(
    not library_path().is_file() and not os.environ.get("CI"), reason="build the emulator first"
)


@pytest.fixture(scope="module", autouse=True)
def reference(tmp_path_factory):
    folder = tmp_path_factory.mktemp("reference")
    rom = (ENVIRONMENT / "rom" / "dendrology_battle.gba").read_bytes()
    (folder / "dendrology_battle.gba").write_bytes(rom)
    (folder / "patched.gba").write_bytes(patch(rom))
    shutil.copy(TASK / "rom.sha256", folder)
    with pytest.MonkeyPatch.context() as changes:
        changes.setattr(verify, "REFERENCE", folder)
        changes.setattr(verify, "ORIGINAL", folder / "dendrology_battle.gba")
        changes.setattr(verify, "PATCHED", folder / "patched.gba")
        changes.setenv("PYTHONPATH", os.pathsep.join(map(str, [TASK / "verifier", ENVIRONMENT, REPO])))
        # As in the verifier image: as root, submissions run as a user who may not start threads.
        changes.setenv("OPENBLAS_NUM_THREADS", "1")
        # Our own two ROMs play the same battles for every submission.
        changes.setattr(Battle, "record", functools.cache(Battle.record))
        if os.environ.get("GRADER_BATTLES") != "all":
            changes.setattr(verify, "SOLO", SOLO[:1])
            changes.setattr(verify, "VERSUS", [VERSUS[0], VERSUS[-1]])
            changes.setattr(verify, "TOO_LATE", TOO_LATE[:1])
            changes.setattr(verify, "KNOCK_OUTS", {name: some[:1] for name, some in KNOCK_OUTS.items()})
        yield


@pytest.fixture
def grade(tmp_path):
    def run(rom):
        file = tmp_path / "patched.gba"
        file.write_bytes(rom)
        return verify.grade(file)

    return run


def failed(verdict):
    return {check.name for check in verdict.checks if not check.passed}


def test_our_patch_passes(grade, original, tmp_path):
    verify.check_pin()
    verdict, shown = grade(patch(original))
    assert (verdict.passed, verdict.reward, failed(verdict)) == (True, 1.0, set())
    film.save(*shown, tmp_path)
    assert (tmp_path / "replay.json").is_file()
    assert len([p for p in (tmp_path / "frames").iterdir() if "_" not in p.name]) == len(shown[1])


@pytest.mark.parametrize("change", mutants.ALLOWED, ids=lambda change: change.__name__)
def test_unusual_patches_pass(grade, original, change):
    verdict, _ = grade(change(original))
    assert verdict.passed, verdict.checks


@pytest.mark.parametrize("change", mutants.MUTANTS, ids=lambda change: change.__name__)
def test_wrong_patches_fail(grade, original, change):
    verdict, _ = grade(change(original))
    assert not verdict.passed
    assert verdict.reward < 1
    assert failed(verdict) >= mutants.MUTANTS[change], verdict.checks


def test_no_rom_no_points(grade, original, tmp_path):
    for rom in (b"", original, original + bytes(1024 * 1024)):
        verdict, _ = grade(rom)
        assert (verdict.passed, verdict.reward) == (False, 0.0)
    link = tmp_path / "link.gba"
    link.symlink_to(tmp_path / "patched.gba")
    for path in (link, tmp_path, tmp_path / "missing"):
        assert verify.grade(path)[0].reward == 0
