from argparse import Namespace

import pytest

from core import cli
from core.errors import InfraError, UsageError
from interfaces import Verdict
from playtester.containers import ContainerError


@pytest.fixture(autouse=True)
def docker_is_there(monkeypatch):
    monkeypatch.setattr(cli.doctor, "require", lambda what: None)


PASSED = Verdict(passed=True, reward=1.0, summary="counted to three")
FAILED = Verdict(passed=False, reward=0.0, summary="counted to zero")


@pytest.mark.parametrize("trouble", [InfraError, ContainerError])
@pytest.mark.parametrize("parallel", [1, 2])
def test_a_task_that_cannot_be_checked_does_not_hide_the_others(repo, monkeypatch, capsys, parallel, trouble):
    def check(task):
        if task.path.name == "count_together":
            raise trouble("docker build failed")
        return PASSED, FAILED

    monkeypatch.setattr(cli, "check", check)
    assert not cli.cmd_check(Namespace(task="all", parallel=parallel, without=[], changed_since=None))
    lines = capsys.readouterr().out.splitlines()
    assert "FAIL count_together: can be checked InfraError: docker build failed" in lines
    assert "ok   count_up: reference solution passes counted to three" in lines
    assert "ok   count_up: empty attempt fails counted to zero" in lines


@pytest.mark.parametrize(
    ("solved", "empty", "fine"), [(PASSED, FAILED, True), (FAILED, FAILED, False), (PASSED, PASSED, False)]
)
def test_the_reference_must_pass_and_doing_nothing_must_fail(repo, monkeypatch, solved, empty, fine):
    monkeypatch.setattr(cli, "check", lambda task: (solved, empty))
    assert cli.cmd_check(Namespace(task="count_up", parallel=1, without=[], changed_since=None)) is fine


def test_a_task_can_be_left_out_and_a_wrong_name_is_an_error(repo, monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "check", lambda task: seen.append(task.path.name) or (PASSED, FAILED))
    assert cli.cmd_check(Namespace(task="all", parallel=1, without=["count_together"], changed_since=None))
    assert seen == ["count_up"]
    with pytest.raises(UsageError):
        cli.cmd_check(Namespace(task="all", parallel=1, without=["count_togethr"], changed_since=None))
