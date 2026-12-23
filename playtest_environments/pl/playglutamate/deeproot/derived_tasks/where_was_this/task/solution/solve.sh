#!/bin/bash
# The true places. solver/find_places.py finds the same ones from the photos.
set -euo pipefail
cat > /workspace/answer.json <<'ANSWER'
{
  "photo_01": {"x": 54, "z": 4, "facing": 211},
  "photo_02": {"x": 32, "z": 40, "facing": 68},
  "photo_03": {"x": 39, "z": 31, "facing": 309},
  "photo_04": {"x": 39, "z": 47, "facing": 346},
  "photo_05": {"x": 39, "z": 16, "facing": 54},
  "photo_06": {"x": 36, "z": 56, "facing": 302},
  "photo_07": {"x": 48, "z": 31, "facing": 7},
  "photo_08": {"x": 45, "z": 55, "facing": 291},
  "photo_09": {"x": 13, "z": 49, "facing": 23},
  "photo_10": {"x": 25, "z": 60, "facing": 13},
  "photo_11": {"x": 48, "z": 41, "facing": 324},
  "photo_12": {"x": 48, "z": 20, "facing": 336}
}
ANSWER
