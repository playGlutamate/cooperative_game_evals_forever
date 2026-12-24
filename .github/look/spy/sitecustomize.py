import faulthandler, os, sys, threading, time
if any("playtester.screen" in w for w in sys.orig_argv) and os.environ.get("LOOK_MARK"):
    def look():
        while not os.path.exists(os.environ["LOOK_MARK"]):
            time.sleep(0.05)
        began = time.monotonic()
        while True:
            time.sleep(1.5)
            print(f"--- {time.monotonic() - began:.1f} s after the close", file=sys.stderr, flush=True)
            faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
    threading.Thread(target=look, daemon=True).start()
