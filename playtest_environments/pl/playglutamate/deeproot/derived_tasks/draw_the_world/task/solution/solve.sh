#!/bin/bash
# The reference painter. It uses the written rule and the agent's own blocks.json.
set -euo pipefail
cp /solution/painter/painter.py /workspace/painter/painter.py
cp /workspace/blocks.json /workspace/painter/blocks.json
