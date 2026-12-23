#!/bin/bash
set -euo pipefail
cd /workspace
patch -p1 < /solution/holes.patch
cp art/hole.png environment/assets/hole.png
