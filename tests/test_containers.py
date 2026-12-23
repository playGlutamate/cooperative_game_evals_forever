import subprocess

from core import containers
from core.tasks import find_task
from tests.test_openai_agent import needs_docker


@needs_docker
def test_an_image_that_is_built_again_stays_the_same():
    """A new image takes the name from the old one, which leaves a moment in which the name leads nowhere."""
    task = find_task("basic_play_test")
    ids = set()
    for _ in range(2):
        tag = containers.build(task, "session")
        command = ["docker", "image", "inspect", "--format", "{{.Id}}", tag]
        ids.add(subprocess.run(command, capture_output=True, check=True, text=True).stdout)
    assert len(ids) == 1
