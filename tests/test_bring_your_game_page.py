"""Follows docs/bring-your-game.md to the letter: every file, every edit and every command, in order."""

import json
import re
import shlex
import subprocess
import sys
import threading
import urllib.error
import urllib.request

from core import containers, page, tasks
from core.probes import load_environment, probe_environment
from core.runner import check
from core.tasks import REPO, find_task
from tests.test_openai_agent import needs_docker
from tests.test_scaffold import empty  # noqa: F401 - a fixture

PAGE = (REPO / "docs" / "bring-your-game.md").read_text(encoding="utf-8")
FENCE = r"```\w*\n(.*?)```"
STEP = re.compile(
    rf"In `(?P<edited>[^`]+)`, change this:\n\n{FENCE}\n\nto this:\n\n{FENCE}"
    rf"|^`(?P<written>playtest_environments/[^`]+)`\n\n{FENCE}"
    r"|^```bash\n(?P<commands>.*?)```",
    re.DOTALL | re.MULTILINE,
)
# These need the whole repository or Docker. The last test does the work of `check`.
ELSEWHERE = ("uv sync", "uv run python -m core.cli check")


def follow(root):
    """Returns what the commands printed."""
    printed = ""
    for step in STEP.finditer(PAGE):
        if step["edited"]:
            file = root / step["edited"]
            text = file.read_text(encoding="utf-8")
            assert text.count(step[2]) == 1, f"{step['edited']} has this once: {step[2]}"
            file.write_text(text.replace(step[2], step[3]), encoding="utf-8")
        elif step["written"]:
            (root / step["written"]).write_text(step[5], encoding="utf-8")
        else:
            for command in step["commands"].strip().splitlines():
                if command.startswith(ELSEWHERE):
                    continue
                words = shlex.split(command)[2:]
                words = words[1:] if words[0] == "python" else ["-m", *words]
                done = subprocess.run(
                    [sys.executable, *words], cwd=root, capture_output=True, encoding="utf-8"
                )
                assert done.returncode == 0, f"{command}\n{done.stdout}{done.stderr}"
                printed += done.stdout
    return printed


def test_every_step_works(empty):  # noqa: F811
    printed = follow(empty)
    assert "ok   same actions give the same states\nok   a saved state resumes exactly" in printed
    assert re.search(r"\d+ passed", printed) and "failed" not in printed
    left = [
        path.name
        for path in empty.glob("playtest_environments/ad/**/*")
        if path.suffix in (".py", ".json", ".md", ".toml") and "stone" in path.read_text("utf-8").lower()
    ]
    assert sorted(left) == ["README.md", "environment.toml"], "step 7 of the page names these"


def test_the_page_has_no_step_that_the_test_overlooks():
    names = ("edited", "written", "commands")
    kinds = [next(name for name in names if step[name]) for step in STEP.finditer(PAGE)]
    assert (kinds.count("edited"), kinds.count("written"), kinds.count("commands")) == (3, 4, 3)


def failing_probe(root):
    """In a process of its own, so that the broken game is not imported for the other tests."""
    command = [sys.executable, "-m", "core.cli", "probe", "marble_tray"]
    done = subprocess.run(command, cwd=root, capture_output=True, encoding="utf-8")
    assert done.returncode == 1
    return done.stdout


def test_plain_chance_is_named_by_the_probe(empty):  # noqa: F811
    follow(empty)
    game = find_task("win_marble_tray").environment_dir
    rules = game / "marble_tray" / "tray.py"
    text = rules.read_text(encoding="utf-8")
    rules.write_text(text.replace('random.Random(f"{self.seed}/{self.tilts}")', "random"), encoding="utf-8")
    said = failing_probe(empty)
    assert "'bump'" in said and "Take all chance from the seed" in said
    assert "Everything that the game remembers" not in said, "one cause, one piece of advice"


def test_the_probe_finds_a_small_thing_that_was_not_saved(empty):  # noqa: F811
    follow(empty)
    directory = find_task("win_marble_tray").environment_dir
    adapter = directory / "marble_tray" / "env.py"
    text = adapter.read_text(encoding="utf-8")
    # The same tilt twice in a row counts double. It is remembered, and not saved.
    text = text.replace(
        "            self._tray.tilt(WAYS[action.name])\n",
        "            self._tray.tilt(WAYS[action.name])\n"
        "            self._tray.tilts += 5 * (getattr(self, '_last', '') == action.name == 'up')\n"
        "            self._last = action.name\n",
    )
    text = text.replace("self._tray = Tray(seed)", "self._tray, self._last = Tray(seed), ''")
    adapter.write_text(text, encoding="utf-8")
    said = failing_probe(empty)
    assert "ok   same actions give the same states" in said
    assert "Saved after" in said and "'tilts'" in said


def test_the_browser_shows_the_moves_and_does_without_a_picture(empty):  # noqa: F811
    follow(empty)
    task = find_task("win_marble_tray")
    game = load_environment(task.environment_dir)
    assert all(c.passed for c in probe_environment(task.environment_dir))
    solution = json.loads((task.directory / "solution" / "actions.json").read_text(encoding="utf-8"))
    with page.PageServer(game, "Marble tray", 0) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}/api/"

        def post(path, body):
            request = urllib.request.Request(address + path, json.dumps(body).encode(), method="POST")
            return json.loads(urllib.request.urlopen(request).read())

        post("step", {"name": "up"})
        assert post("step", {"name": "fly"})["moves"] == ["up"]
        assert post("reset", {})["moves"] == []
        for name in [*solution[0]["arguments"]["actions"], "up"]:
            reply = post("step", {"name": name})
        assert reply["status"] == "won"
        assert reply["moves"] == solution[0]["arguments"]["actions"], "a move after the end is not one"

        def no_picture():
            raise NotImplementedError

        game.render_png = no_picture
        try:
            urllib.request.urlopen(address + "frame.png")
            raise AssertionError("there is no picture to send")
        except urllib.error.HTTPError as error:
            assert error.code == 404
        server.shutdown()


@needs_docker
def test_the_result_passes_check_in_the_real_containers(empty):  # noqa: F811
    assert containers.REPO == tasks.ENVIRONMENTS.parent == empty
    follow(empty)
    solved, nothing = check(find_task("win_marble_tray"))
    assert solved.passed and not nothing.passed and nothing.reward == 0
