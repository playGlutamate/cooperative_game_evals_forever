"""`playtester containers`: what is there, `build` ahead of time, and `clean` to free the disk."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playtester.commands import Commands
    from playtester.containers import Engine

ORDER = 80


def add_command(commands: Commands) -> None:
    parser = commands.add_parser(
        "containers",
        help="build, list or remove the images that games run in",
        description="Without a word: lists the images of playtester on this machine. `build` makes one "
        "ahead of time, so that the first run does not wait for it. `clean` removes them all; the next run "
        "builds what it needs again.",
    )
    parser.add_argument("what", nargs="?", choices=["list", "build", "clean"], default="list")
    parser.add_argument(
        "image", nargs="?", help="base, screen, browser or godot:<version>; else the one in playtester.toml"
    )
    parser.add_argument("--use", choices=["auto", "docker", "podman"], default="auto")
    parser.set_defaults(run=run)


def run(args: argparse.Namespace) -> int:
    from playtester.containers import find_engine, our_images, remove_images

    engine = find_engine(args.use)
    if args.what == "build":
        print(f"ready: {_build(engine, args.image)}")
    elif args.what == "clean":
        print(f"removed {remove_images(engine)} images")
    else:
        images = our_images(engine)
        for name, size in images:
            print(f"{name}  {size}")
        if not images:
            print(f"{engine.name} has no image of playtester yet. The first run builds what it needs.")
    return 0


def _build(engine: Engine, image: str | None) -> str:
    from playtester.containers import ensure_image
    from playtester.settings import find_settings, load_settings

    if image is not None or find_settings() is None:
        return ensure_image(engine, image or "screen")
    settings = load_settings()
    wanted = settings.container
    return ensure_image(
        engine,
        wanted.image or ("browser" if settings.game.url else "screen"),
        packages=wanted.packages,
        dockerfile=settings.root / wanted.dockerfile if wanted.dockerfile else None,
    )
