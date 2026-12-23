#!/bin/sh
# Runs once, when the container is created: everything the README asks for, and the Game Boy Advance emulator.
set -eu
cd "$(dirname "$0")/.."

pip install --user --quiet --disable-pip-version-check uv cmake
export PATH="$HOME/.local/bin:$PATH"
uv sync --all-extras
playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/build.sh
