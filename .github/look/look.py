"""How often a helper still writes after end_all, the old way and the new, on a busy machine."""
import subprocess, sys, tempfile, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).parents[2]))
from playtester import programs

BEAT = "import sys, time\nwhile True:\n    open(sys.argv[1], 'a').write('x'); time.sleep(0.002)"
START = "import subprocess, sys; [subprocess.Popen([sys.executable, '-c', sys.argv[1], sys.argv[2] + str(i)], stdin=subprocess.DEVNULL) for i in range(4)]; sys.stdin.read()"

def old(job):
    programs._windows.TerminateJobObject(job, 1)
    programs._windows.CloseHandle(job)

new = programs._end_job

def once(_):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        beats = Path(folder) / "beats"
        process = subprocess.Popen([sys.executable, "-c", START, BEAT, str(beats)], stdin=subprocess.PIPE)
        programs.hold(process)
        held = process.pid in programs._jobs
        files = [Path(f"{beats}{i}") for i in range(4)]
        end = time.monotonic() + 30
        while not all(f.exists() for f in files) and time.monotonic() < end:
            time.sleep(0.01)
        began = time.monotonic()
        programs.end_all(process)
        took = time.monotonic() - began
        sizes = [f.stat().st_size for f in files]
        deleted = True
        try:
            for f in files: f.rename(str(f) + "x")
        except OSError: deleted = False
        time.sleep(0.3)
        after = [Path(str(f) + "x") if Path(str(f) + "x").exists() else f for f in files]
        return held, [f.stat().st_size for f in after] != sizes, not deleted, took

for name, way in (("old", old), ("new", new), ("old", old), ("new", new)):
    programs._end_job = way
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(once, range(160)))
    print(f"@@ {name}: {len(results)} runs, held {sum(r[0] for r in results)}, wrote afterwards {sum(r[1] for r in results)}, file still in use {sum(r[2] for r in results)}, longest {max(r[3] for r in results):.2f} s", flush=True)
