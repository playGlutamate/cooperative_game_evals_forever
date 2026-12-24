import os, subprocess, sys, tempfile, time
from pathlib import Path

here = Path(__file__).parent
repo = here.parents[1]
TEST = "tests/playtester/test_page_words.py::test_an_adapter_without_a_mistake"


def worker(number, end):
    n = bad = 0
    while time.monotonic() < end:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as looks:
            env = {
                **os.environ,
                "LOOK_DIR": looks,
                "PYTHONPATH": os.pathsep.join([str(here / "spy"), str(repo)]),
            }
            began = time.monotonic()
            done = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", TEST, "--confcutdir", "tests/playtester"],
                cwd=repo,
                env=env,
                capture_output=True,
                text=True,
                errors="replace",
            )
            n += 1
            if done.returncode:
                bad += 1
                print(
                    f"@@@ worker {number} FAILED after {time.monotonic() - began:.0f} s",
                    "\n".join(l for l in done.stdout.splitlines() if "found=" in l or "FAILED" in l)[:1500],
                    flush=True,
                )
                for file in sorted(Path(looks).glob("*.txt")):
                    print(
                        "@@",
                        file.name,
                        "\n" + "\n".join(file.read_text(encoding="utf-8").splitlines()[-45:]),
                        flush=True,
                    )
            else:
                for file in Path(looks).glob("*.txt"):
                    for line in file.read_text(encoding="utf-8").splitlines():
                        if "taskkill took" in line:
                            print("kill", line[:300], flush=True)
    print(f"@@@ worker {number}: {n} runs, {bad} failed", flush=True)


if len(sys.argv) > 1:
    worker(int(sys.argv[1]), time.monotonic() + float(sys.argv[2]))
else:
    jobs = [
        subprocess.Popen([sys.executable, __file__, str(i), os.environ.get("LOOK_SECONDS", "480")])
        for i in range(8)
    ]
    for job in jobs:
        job.wait()
