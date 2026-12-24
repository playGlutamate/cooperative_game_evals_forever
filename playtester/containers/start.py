"""From playtester.toml to a running program."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING

from playtester.containers.box import Box, Limits, open_box
from playtester.containers.engine import Engine
from playtester.containers.images import ensure_image, say_on_stderr

if TYPE_CHECKING:
    from playtester.settings import Settings


def image_for(settings: Settings) -> str:
    """A page needs a browser. Every other game gets a screen, because pictures are worth it."""
    if settings.container.image:
        return settings.container.image
    return "browser" if settings.game.how == "screen" and settings.game.url else "screen"


def box_for(
    settings: Settings,
    command: Sequence[str],
    *,
    env: Mapping[str, str],
    address: str | None = None,
    say: Callable[[str], None] = say_on_stderr,
) -> Box:
    """Start `command` as [container] wants it, also when that is without a container."""
    wanted = settings.container
    return open_box(
        command,
        folder=settings.folder,
        env=env,
        address=address,
        isolation=wanted.use,
        image=image_for(settings),
        dockerfile=settings.root / wanted.dockerfile if wanted.dockerfile else None,
        packages=wanted.packages,
        screen=settings.screen.size,
        writable=wanted.writable,
        limits=Limits(memory=wanted.memory, cpus=wanted.cpus, seconds=wanted.seconds, network=wanted.network),
        say=say,
    )


def build_for(settings: Settings, engine: Engine, say: Callable[[str], None] = say_on_stderr) -> str:
    """Build the game's image ahead of time, so that the first run does not wait for it."""
    wanted = settings.container
    dockerfile = settings.root / wanted.dockerfile if wanted.dockerfile else None
    return ensure_image(engine, image_for(settings), packages=wanted.packages, dockerfile=dockerfile, say=say)
