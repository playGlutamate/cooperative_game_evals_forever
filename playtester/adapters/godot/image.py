"""An image with Godot in it, for machines that have none, such as those of GitHub Actions."""

from __future__ import annotations

# The last release of each version. A version that is not here is fetched as it first came out.
LATEST = {(4, 4): "4.4.1", (4, 5): "4.5.2", (4, 6): "4.6.3", (4, 7): "4.7.2"}
NEWEST = (4, 8)


def name(version: tuple[int, int] | None) -> str:
    """The image of `playtester.containers` with this Godot. It is built once, from the official release."""
    version = version or NEWEST
    return f"godot:{LATEST.get(version, '{}.{}'.format(*version))}"
