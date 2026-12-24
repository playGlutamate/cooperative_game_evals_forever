import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

here = Path(__file__).parent
repo = here.parents[1]
TEST = "tests/playtester/test_page_words.py::test_an_adapter_without_a_mistake"
OTHERS = [f"tests/playtester/test_{name}.py" for name in "monogame csharp threejs screen programs wire devtools".split()]
SECONDS = float(os.environ.get("LOOK_SECONDS", "480"))
PYTEST = [sys.executable, "-m", "pytest", "--confcutdir", "tests/playtester"]


def seconds(line):
    return float(line.split(" ")[1])


def worker(number):
    end = time.monotonic() + SECONDS
    n = bad = 0
    while time.monotonic() < end:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as looks:
            path = os.pathsep.join([str(here / "spy"), str(repo)])
            env = {**os.environ, "LOOK_DIR": looks, "PYTHONPATH": path}
            began = time.monotonic()
            done = subprocess.run([*PYTEST, TEST], cwd=repo, env=env, capture_output=True, text=True, errors="replace")
            n += 1
            if done.returncode:
                bad += 1
                said = [line for line in done.stdout.splitlines() if "found=" in line or "FAILED" in line or "no such" in line]
                print(f"@@@ worker {number} FAILED after {time.monotonic() - began:.0f} s", said[:4], flush=True)
            for file in sorted(Path(looks).glob("*.txt")):
                lines = file.read_text(encoding="utf-8").splitlines()
                if done.returncode:
                    print("@@", file.name, *[line[:3000] for line in lines[-45:]], sep="\n", flush=True)
                for line in lines:
                    if "taskkill took" in line and "code 0" not in line:
                        print("kill", line[:3000], flush=True)
                closing = [line for line in lines if ":close <" in line and "browser.py" in line]
                print("closing", round(seconds(closing[-1]) - seconds(closing[0]) + 1) if closing else 0, flush=True)
    print(f"@@@ worker {number}: {n} runs, {bad} failed", flush=True)


if len(sys.argv) > 1:
    worker(int(sys.argv[1]))
else:
    jobs = [subprocess.Popen([sys.executable, __file__, str(i)]) for i in range(5)]
    end = time.monotonic() + SECONDS
    while time.monotonic() < end:  # what else a job of the checks does meanwhile
        other = subprocess.run([*PYTEST, "-n", "3", *OTHERS], cwd=repo, capture_output=True, text=True, errors="replace")
        lines = other.stdout.splitlines()
        print("@@@ others:", [line[:300] for line in lines if "passed" in line or "FAILED" in line], flush=True)
    for job in jobs:
        job.wait()
