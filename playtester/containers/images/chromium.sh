#!/bin/sh
# Chromium's own sandbox needs rights that this container does not have. The container is the wall here.
exec /opt/chromium/headless-shell --no-sandbox --disable-dev-shm-usage "$@"
