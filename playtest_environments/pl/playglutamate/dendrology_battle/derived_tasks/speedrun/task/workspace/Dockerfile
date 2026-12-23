FROM python:3.12-slim AS emulator
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates cmake g++ git make && rm -rf /var/lib/apt/lists/*
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/build.sh playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/CMakeLists.txt playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/gba_host.c playtest_environments/pl/playglutamate/dendrology_battle/environment/emulator/gba_host.h /emulator/
RUN /emulator/build.sh /emulator/build

FROM python:3.12-slim
RUN pip install --no-cache-dir pillow==13.0.0 numpy==2.5.5 capstone==5.0.9
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/gba GBA_HOST_LIBRARY=/opt/gba/libgba_host.so
WORKDIR /workspace
# Only the emulator itself. The rest of the environment's code says where the game keeps what.
COPY --from=emulator /emulator/build/libgba_host.so /opt/gba/
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/dendrology_battle/emulator.py /opt/gba/gba.py
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/speedrun/task/workspace/clock.py ./
