"""A game must not change unseen under tasks that have rollouts."""

import json
import re

import pytest

from core import seal
from core.errors import UsageError
from core.rollouts import load_catalog, validate
from core.tasks import ENVIRONMENTS, all_tasks
from tests.conftest import make_record, write_json


def test_no_game_has_changed_under_its_posted_rollouts():
    files = sorted(ENVIRONMENTS.glob("*/*/*/environment/environment.toml"))
    problems = {file.parent.parent.name: seal.problem(file.parent) for file in files}
    assert not any(problems.values()), problems


def test_every_dockerfile_is_understood():
    """Tasks whose Dockerfile names the environment must have copied files, or a change would go unseen."""
    for task in all_tasks():
        text = "".join(f.read_text("utf-8") for f in task.directory.rglob("Dockerfile"))
        named = set(re.findall(rf"{ENVIRONMENTS.name}/([^/\s]+/[^/\s]+/[^/\s]+)/environment\b", text))
        copied = {f.relative_to(ENVIRONMENTS).parts[:3] for f in seal.copied_files(task.path)}
        assert {"/".join(parts) for parts in copied} == named, task.id


@pytest.fixture
def game(repo):
    """The small game of these tests, with one posted rollout and a file that the task does not copy."""
    environment, task = repo.environment, repo.task
    (task.directory / "verifier").mkdir(exist_ok=True)
    home = environment.relative_to(environment.parents[4]).as_posix()
    (task.directory / "verifier" / "Dockerfile").write_text(
        f"FROM x AS y\nCOPY --from=y /a /b\nCOPY --chown=me \\\n  {home}/counter {home}/lev*.txt /app/\n",
        "utf-8",
    )
    (environment / "counter").mkdir(exist_ok=True)
    (environment / "counter" / "rules.py").write_text("ONE = 1\n", "utf-8")
    (environment / "level.txt").write_text("a", "utf-8")
    (environment / "notes.md").write_text("a", "utf-8")
    # The fixture's rollout was made before the task had a verifier.
    write_json(repo.rollout / "rollout.json", make_record(task))
    return repo


def raise_version(environment, new):
    file = environment / "environment.toml"
    text = file.read_text("utf-8")
    file.write_text(text.replace(f'version = "{seal.version(environment)}"', f'version = "{new}"'), "utf-8")


def test_only_the_files_that_a_task_copies_count(game):
    environment = game.environment
    assert "is not sealed" in seal.problem(environment)
    assert seal.seal(environment)
    assert not seal.seal(environment)
    (environment / "notes.md").write_text("b", "utf-8")
    (environment / "counter" / "__pycache__").mkdir()
    (environment / "counter" / "__pycache__" / "rules.pyc").write_bytes(b"x")
    assert seal.problem(environment) is None
    (environment / "level.txt").write_text("b", "utf-8")
    assert "the change, or raise" in seal.problem(environment)
    (environment / "level.txt").write_text("a", "utf-8")
    assert seal.problem(environment) is None
    (environment / "counter" / "new.py").write_text("", "utf-8")
    assert "the change, or raise" in seal.problem(environment)


@pytest.mark.parametrize("folder", ["environment/counter", "derived_tasks/other/task/verifier"])
def test_files_of_another_game_or_task_count_too(game, folder):
    environment = game.environment
    seal.seal(environment)
    before = seal.digest(game.task.path, environment)
    other = environment.parent.parent / "other_game" / folder
    other.mkdir(parents=True)
    (other / "rules.py").write_text("ONE = 1\n", "utf-8")
    assert seal.digest(game.task.path, environment) == before  # not copied yet

    home = other.relative_to(environment.parents[4]).as_posix()
    dockerfile = game.task.directory / "verifier" / "Dockerfile"
    dockerfile.write_text(dockerfile.read_text("utf-8") + f"COPY {home}/rules.py /other/\n", "utf-8")
    first = seal.digest(game.task.path, environment)
    (other / "rules.py").write_text("ONE = 2\n", "utf-8")
    assert len({before, first, seal.digest(game.task.path, environment)}) == 3
    assert "from another task" in seal.problem(environment)


def test_a_change_needs_a_new_version_and_ends_the_old_rollouts(game):
    environment, task = game.environment, game.task
    old = seal.version(environment)
    seal.seal(environment)
    (environment / "counter" / "rules.py").write_text("ONE = 2\n", "utf-8")
    with pytest.raises(UsageError, match="raise `version`"):
        seal.seal(environment)
    raise_version(environment, "9.0.0")
    assert "is not sealed" in seal.problem(environment)
    assert seal.seal(environment)
    assert seal.problem(environment) is None
    assert not seal.is_current(task, old)
    assert seal.is_current(task, "9.0.0")
    assert set(json.loads((environment.parent / seal.SEAL).read_text("utf-8"))) == {old, "9.0.0"}


def test_a_new_version_with_the_same_files_keeps_the_rollouts(game):
    old = seal.version(game.environment)
    seal.seal(game.environment)
    raise_version(game.environment, "9.0.0")
    (game.environment / "notes.md").write_text("b", "utf-8")
    seal.seal(game.environment)
    assert seal.is_current(game.task, old)
    assert not seal.is_current(game.task, "0.0.7")  # never sealed, so nobody knows


def failed(checks):
    return {check.name for _, found in checks for check in found if not check.passed}


def test_validate_and_the_catalog_say_so(game):
    environment = game.environment
    assert failed(validate()) == {"the game is as sealed"}
    seal.seal(environment)
    assert failed(validate()) == set()
    (environment / "level.txt").write_text("b", "utf-8")
    assert failed(validate()) == {"the game is as sealed"}
    raise_version(environment, "9.0.0")
    seal.seal(environment)
    assert failed(validate()) == {"environment is current"}
    assert [r.current for r in load_catalog().rollouts] == [False]


@pytest.mark.parametrize(
    "text",
    [
        'COPY ["a", "b"]',
        'COPY --chown=me ["a", "b"]',
        "ARG GAME=x\nCOPY games/$GAME /app",
        "copy . /app",
        "ADD ./ /app",
        "ONBUILD COPY a b",
        "RUN --mount=type=bind,source=a,target=/a cat /a",
        "RUN --mount=source=a,target=/a cat /a",  # bind is what Docker takes if no type is named
        "RUN --mount=target=/a cat /a",
        "RUN --mount=type=cache,target=/c --mount=target=/a cat /a",
        "RUN <<EOF\nCOPY a b\nEOF",
        "COPY <<EOF /b\ntext\nEOF",
    ],
)
def test_a_form_that_is_not_read_is_refused(tmp_path, text):
    file = tmp_path / "some_task" / "task" / "session" / "Dockerfile"
    file.parent.mkdir(parents=True)
    file.write_text(f"FROM x\n{text}\n", "utf-8")
    with pytest.raises(UsageError, match=r"some_task: .* session/Dockerfile copies"):
        seal.sources(file)


def test_comments_flags_and_long_lines_are_read(tmp_path):
    file = tmp_path / "Dockerfile"
    file.write_text(
        "FROM x AS y\n# COPY no /no\nCOPY --from=y [weird] $THING /b\nADD --checksum=1 https://a.b/c /c\n"
        "Copy --link one \\\n  # a comment inside\n  two/ \\\n  three*.txt /app/$TO/\nRUN echo $HOME\n"
        "RUN --mount=type=cache,target=/c --mount=target=/t,type=tmpfs true\n",
        "utf-8",
    )
    assert seal.sources(file) == ["one", "two/", "three*.txt"]
