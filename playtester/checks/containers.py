"""Docker or Podman, if this game wants a container."""

from __future__ import annotations

from playtester.checks import Need, Place
from playtester.containers.engine import find_engine
from playtester.containers.errors import ContainerError

TITLE = "Containers"
ORDER = 40
LEAST_MEMORY = 4 * 1024**3


def needs(place: Place) -> list[Need]:
    if place.settings is None:
        return []
    use = place.settings.container.use
    optional = use == "none"
    try:
        engine = find_engine("auto" if optional else use)
    except ContainerError as error:
        without = "not needed: this game runs directly on this machine. " if optional else ""
        return [
            Need(
                "Docker or Podman", ok=False, detail=without + error.message, fix=error.fix, optional=optional
            )
        ]
    memory = engine.memory / 1024**3
    found = [
        Need("Docker or Podman", ok=True, detail=f"{engine.name}, {engine.cpus} processors, {memory:.0f} GB")
    ]
    if engine.memory < LEAST_MEMORY and not optional:
        fix = "give Docker Desktop more memory: Settings, Resources"
        found.append(Need("4 GB of memory", ok=False, detail=f"{memory:.1f} GB", fix=fix, optional=True))
    return found
