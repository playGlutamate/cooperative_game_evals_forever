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
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head/task/shared/ playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head/task/session/duel_session.py playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/head_to_head/task/session/move_texts.py ./
CMD ["python", "/app/duel_session.py"]
