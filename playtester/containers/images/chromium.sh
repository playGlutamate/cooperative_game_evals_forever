#!/bin/sh
# Chromium's own sandbox needs rights that this container does not have. The container is the wall here, also for
# WebGL in software, which Chromium calls unsafe because it runs without that sandbox.
exec /opt/chromium/headless-shell --no-sandbox --disable-dev-shm-usage --enable-unsafe-swiftshader "$@"
