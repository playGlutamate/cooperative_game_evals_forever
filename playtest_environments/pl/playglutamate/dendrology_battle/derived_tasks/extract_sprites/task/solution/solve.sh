#!/bin/bash
set -euo pipefail
python "$(dirname "$0")/extract.py" /workspace/dendrology_battle.gba /workspace/sprites
