#!/bin/bash
set -euo pipefail
cp /solution/bot/* /workspace/bot/
# A bot may bring the rules along. Only its own folder is there when it is graded.
mkdir -p /workspace/bot/wickerwood
cp /workspace/wickerwood/{__init__,cards,engine}.py /workspace/bot/wickerwood/
