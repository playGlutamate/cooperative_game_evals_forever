"""Play any Carrot Count Sheep level: `uv run python <this file> <level.txt>`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ENVIRONMENT = Path(__file__).resolve().parents[2] / "environment"
REPOSITORY = next(p for p in ENVIRONMENT.parents if (p / "interfaces").is_dir())
sys.path[:0] = [str(ENVIRONMENT), str(REPOSITORY)]

from carrot_count_sheep.env import CarrotCountSheepEnv  # noqa: E402
from carrot_count_sheep.server import DEFAULT_PORT, HOST, GameServer  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("level", type=Path)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()
    try:
        env = CarrotCountSheepEnv(args.level)
        server = GameServer(args.port)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    server.env = env
    with server:
        print(f"{args.level.name} is at http://{HOST}:{server.server_port} (Ctrl+C stops it)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()


if __name__ == "__main__":
    main()
