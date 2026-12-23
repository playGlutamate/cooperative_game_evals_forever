"""Play from any folder: `uv run python <path to this file>`. Puts the imports in place, then runs the CLI."""

import sys
from pathlib import Path

ENVIRONMENT = Path(__file__).resolve().parent
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from crew.page import main as open_page  # noqa: E402
from crew.server import main as play_together  # noqa: E402
from hush.__main__ import main  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv) and not {"--crew", "--crew-mate"} & set(sys.argv):
        print(
            "With friends, each on their own phone: --crew. With --local too: only windows on this machine.\n"
        )
    if "--crew-mate" in sys.argv:
        from crew.mate import main as send_a_mate

        send_a_mate([argument for argument in sys.argv[1:] if argument != "--crew-mate"])
        sys.exit()
    if "--crew" in sys.argv:
        play_together([argument for argument in sys.argv[1:] if argument != "--crew"])
        sys.exit()
    if not any(argument.startswith(("--moves", "--orders", "-h", "--help")) for argument in sys.argv[1:]):
        open_page(sys.argv[1:])
        sys.exit()
    # `core.cli play` calls a list of inputs `--moves` in every game. Here they are orders.
    main(["--orders" if argument == "--moves" else argument for argument in sys.argv[1:]])
