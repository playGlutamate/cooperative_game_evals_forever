"""`patch_turbosmak` and `patch_turbosmak_no_emulator` must ask for the same and grade alike.

A task folder has to be complete by itself, so both have a copy. To change something, change it here and run
`python <this file>`, which copies it over.
"""

import shutil
from pathlib import Path

NAME = "patch_turbosmak"
TASK = Path(__file__).resolve().parent.parent / "task"
TWIN = TASK.parent.parent / f"{NAME}_no_emulator" / "task"
DEMANDS = "## The new move"


def twin_files() -> dict[str, bytes]:
    """What the other folder must hold: the grader and the solution, with its own name in the paths."""
    found = {}
    for folder in ("solution", "verifier"):
        for file in sorted(
            p for p in (TASK / folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts
        ):
            found[file.relative_to(TASK).as_posix()] = file.read_bytes()
    found["rom.sha256"] = (TASK / "rom.sha256").read_bytes()
    dockerfile = "verifier/Dockerfile"
    found[dockerfile] = found[dockerfile].replace(f"/{NAME}/".encode(), f"/{NAME}_no_emulator/".encode())
    return found


def test_both_tasks_have_the_same_grader_and_solution():
    twin = {
        p.relative_to(TWIN).as_posix(): p.read_bytes()
        for p in TWIN.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    own = {"instruction.md", "task.toml", "workspace/Dockerfile"}
    assert {name: data for name, data in twin.items() if name not in own} == twin_files()


def test_both_prompts_demand_the_same():
    ours, theirs = ((task / "instruction.md").read_text("utf-8") for task in (TASK, TWIN))
    assert ours[ours.index(DEMANDS) :] == theirs[theirs.index(DEMANDS) :]
    assert ours.split("## What you have")[0] == theirs.split("## What you have")[0]


def test_the_twin_gives_no_emulator_away():
    dockerfile = (TWIN / "workspace" / "Dockerfile").read_text("utf-8")
    copied = [line.split()[1:] for line in dockerfile.splitlines() if line.startswith("COPY")]
    assert [sources for *sources, _ in copied] == [
        ["playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba"]
    ]
    assert "No Game Boy Advance emulator is provided" in (TWIN / "instruction.md").read_text("utf-8")


if __name__ == "__main__":
    for folder in ("solution", "verifier"):
        shutil.rmtree(TWIN / folder, ignore_errors=True)
    for name, data in twin_files().items():
        (TWIN / name).parent.mkdir(parents=True, exist_ok=True)
        (TWIN / name).write_bytes(data)
