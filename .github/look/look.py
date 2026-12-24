import os, re, subprocess, sys, tempfile, time
from pathlib import Path
here = Path(__file__).parent; repo = here.parents[1]
sys.path[:0] = [str(repo)]
def one(number):
    folder = Path(tempfile.mkdtemp()); os.environ["LOOK_MARK"] = str(folder / "mark")
    os.environ["PYTHONPATH"] = os.pathsep.join([str(here / "spy"), str(repo)])
    text = (repo / "tests/playtester/test_page_words.py").read_text(encoding="utf-8")
    page = re.search(r'PAGE = """(.*?)"""', text, re.S)[1].replace("CONTROLS", "false").replace("SECRET", "secret: 7")
    (folder / "index.html").write_text(page, encoding="utf-8")
    (folder / "playtester.toml").write_text('[game]\nurl = "index.html"\n[screen]\nsize = "320x200"\n', encoding="utf-8")
    from playtester.conformance import _Probe, start_of
    from playtester.settings import load_settings
    settings = load_settings(folder)
    probe = _Probe(start_of(settings), settings.game.answer_seconds)
    running = probe.running
    way = "close" if number % 2 else "quit"
    began = time.monotonic()
    if way == "quit": probe.ask("quit")
    Path(os.environ["LOOK_MARK"]).touch()
    if way == "close": running.link.close()
    code = running.box.wait(25)
    took = time.monotonic() - began
    print(f"{way} {took:.1f} s, exit code {code}", flush=True)
    if took > 6: print(running.box.log(400), flush=True)
    probe.stop()
if len(sys.argv) > 1:
    end = time.monotonic() + float(sys.argv[2]); n = int(sys.argv[1])
    while time.monotonic() < end: one(n); n += 1
else:
    seconds = os.environ.get("LOOK_SECONDS", "240")
    jobs = [subprocess.Popen([sys.executable, __file__, str(i), seconds]) for i in range(6)]
    for job in jobs: job.wait()
