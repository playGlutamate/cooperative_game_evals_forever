#!/bin/bash
# The grader has no copy of the game, so the planner brings its own.
set -euo pipefail
cp /solution/planner/*.py /workspace/planner/
cp -r /workspace/neapholm /workspace/interfaces /workspace/planner/
