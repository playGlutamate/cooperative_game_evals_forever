import os, sys, threading, time, traceback

where = os.environ.get("LOOK_DIR")
if where and any("playtester.screen" in w for w in sys.orig_argv):
    import subprocess

    out = open(os.path.join(where, f"{os.getpid()}.txt"), "a", encoding="utf-8")
    began = time.monotonic()
    main = threading.main_thread().ident

    def say(text):
        out.write(f"{time.strftime('%H:%M:%S')} +{time.monotonic() - began:.1f} {text}\n")
        out.flush()

    real = subprocess.run

    def run(command, *a, **k):
        if command and command[0] == "taskkill":
            t = time.monotonic()
            say(f"taskkill {command}")
            done = real(command, *a, **k)
            say(
                f"taskkill took {time.monotonic() - t:.1f} s, code {done.returncode}, {done.stdout!r} {done.stderr!r}"
            )
            return done
        return real(command, *a, **k)

    subprocess.run = run
    if os.environ.get("LOOK_OLD"):
        import playtester.programs as programs
        def old(process):
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
            process.wait()
        programs.hold, programs.end_all = (lambda process: None), old

    def look():
        while True:
            frame = sys._current_frames().get(main)
            stack = traceback.extract_stack(frame)[-7:] if frame else []
            say(" < ".join(f"{os.path.basename(f.filename)}:{f.lineno}:{f.name}" for f in reversed(stack)))
            time.sleep(1)

    threading.Thread(target=look, daemon=True).start()
