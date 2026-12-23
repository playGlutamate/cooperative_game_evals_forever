#!/bin/bash
set -euo pipefail
cd /workspace/bot
mv bot.py alone.py
cp /solution/bot/* .
# In the repository the bot that plays alone is called `bot`, and here that name is the pair's.
sed -i 's/^from bot import /from alone import /' pair.py
