#!/bin/bash
# Works from the pictures, as the agent has to. It does not know the answer.
set -euo pipefail
python /solution/read_pictures.py > /workspace/answer.json
cat /workspace/answer.json
