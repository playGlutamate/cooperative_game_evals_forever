"""What comes out of a workspace, in real containers: the files that a grader will see."""

import pytest

from core import containers
from core.probes import PROBE_IMAGE
from tests.test_openai_agent import needs_docker

MAKE = r"""
umask 022; mkdir -p out/deep/er 'out/a:b' && cd out
echo one > plain.txt; echo all > open.txt; chmod 666 open.txt; touch -d @1000000000 plain.txt
echo two > deep/er/two.txt; echo odd > 'a:b/back\slash.txt'
printf '#!/bin/sh\n' > run.sh; chmod 6755 run.sh; echo x > closed.txt; chmod 000 closed.txt
ln plain.txt second-name.txt; ln -s /etc/passwd link; ln -s /etc folder-link; mkfifo pipe; mkdir empty shut
echo in > shut/in.txt; chmod 000 shut
cd ..; ln -s out/plain.txt only-a-link; ln -s out only-a-folder-link
truncate -s 300M large; mkdir many && cd many && for i in $(seq 70); do mkdir d && cd d; done
"""


@pytest.fixture(scope="module")
def workspace():
    containers.docker("pull", "-q", PROBE_IMAGE, timeout=300)
    with containers.Workspace(PROBE_IMAGE, "/tmp") as space:
        assert space.bash(MAKE) == (0, "")
        yield space


@needs_docker
def test_a_folder_comes_out_with_its_ordinary_files(workspace, tmp_path):
    target = tmp_path / "out"
    assert workspace.copy_out("/tmp/out", target)
    found = {p.relative_to(target).as_posix(): p for p in target.rglob("*")}
    assert set(found) == {
        "plain.txt", "deep", "deep/er", "deep/er/two.txt", "a:b", "a:b/back\\slash.txt", "run.sh",
        "closed.txt", "second-name.txt", "open.txt", "empty", "shut", "shut/in.txt",
    }  # fmt: skip
    assert found["second-name.txt"].read_text() == "one\n"
    assert found["shut/in.txt"].read_text() == "in\n"
    assert found["closed.txt"].read_text() == "x\n"
    times = {name: int(found[name].stat().st_mtime) for name in ("plain.txt", "second-name.txt")}
    assert times == {"plain.txt": 1_000_000_000, "second-name.txt": 1_000_000_000}
    # run.sh has the setuid and setgid bits in the container, and must not have them here.
    modes = {name: oct(p.stat().st_mode & 0o7777) for name, p in found.items()}
    assert modes["run.sh"] == "0o755" and modes["shut"] == "0o755"
    assert modes["plain.txt"] == "0o644" and modes["closed.txt"] == "0o600"
    assert modes["open.txt"] == "0o666"


@needs_docker
def test_one_file_comes_out_under_the_name_that_we_give(workspace, tmp_path):
    assert workspace.copy_out("/tmp/out/run.sh", tmp_path / "x")
    assert (tmp_path / "x").read_text() == "#!/bin/sh\n"


@needs_docker
@pytest.mark.parametrize(
    "path",
    ["/tmp/none", "/tmp/only-a-link", "/tmp/only-a-folder-link", "/tmp/out/pipe", "/dev/zero", "/tmp/large",
     "/tmp/many"],
)  # fmt: skip
def test_what_cannot_be_collected_counts_as_missing(workspace, tmp_path, path):
    assert not workspace.copy_out(path, tmp_path / "x")
    assert not (tmp_path / "x").exists()
