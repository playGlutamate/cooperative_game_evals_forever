# The emulator host

`gba_host.c` is a small C library around [mGBA](https://github.com/mgba-emu/mgba) 0.10.5, commit
`26b7884bc25a5933960f3cdcd98bac1ae14d42e2`. `build.sh` downloads that commit, checks it and writes
`build/libgba_host.dylib` or `.so`. `../dendrology_battle/emulator.py` is its Python side. Set `GBA_HOST_LIBRARY` to
use a library from another place.

It uses mGBA's own replacement for the console's BIOS, and never looks for another one or for settings on the
computer. The same ROM, buttons and memory writes give the same pictures and memory on arm64 and amd64.

## In a task image

Paste this **exactly**, with nothing added above it, so that every image shares one cached build:

```dockerfile
FROM python:3.12-slim AS emulator
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates cmake g++ git make && rm -rf /var/lib/apt/lists/*
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/build.sh playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/CMakeLists.txt playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/gba_host.c playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/gba_host.h /emulator/
RUN /emulator/build.sh /emulator/build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY --from=emulator /emulator/build/libgba_host.so emulator/build/
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/dendrology_battle/ dendrology_battle/
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/ rom/
```

Then add the task's own files. The image needs no other package and no network when it runs.

## Licences

The host is Apache-2.0 like the rest of the repository's code. mGBA is by Jeffrey Pfau and contributors, under the
[Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/). It is used unmodified, and its source is at the commit
above: <https://github.com/mgba-emu/mgba/tree/26b7884bc25a5933960f3cdcd98bac1ae14d42e2>. A built library contains
mGBA, so pass this notice on with it. mGBA itself includes blip_buf (LGPL 2.1 or later) and inih (BSD 3-clause).
