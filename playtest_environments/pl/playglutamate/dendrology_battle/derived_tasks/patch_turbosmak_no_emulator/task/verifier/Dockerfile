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
RUN pip install --no-cache-dir pillow==13.0.0 numpy==2.5.5
# More threads than processors only slow numpy down, and the submission's process may not start any.
ENV OPENBLAS_NUM_THREADS=1
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator/task/rom.sha256 playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator/task/solution/patch.py /reference/
# Our own patch shows what the new name and a knock-out look like. Only root may read it.
RUN cp rom/dendrology_battle.gba /reference/ && cd /reference && sha256sum -c rom.sha256 && python patch.py dendrology_battle.gba patched.gba && chmod 700 /reference
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/patch_turbosmak_no_emulator/task/verifier/ /verifier/
WORKDIR /verifier
CMD ["python", "verify.py"]
