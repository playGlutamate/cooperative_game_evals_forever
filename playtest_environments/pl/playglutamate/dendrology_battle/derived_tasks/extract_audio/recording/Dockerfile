# Records the running game and compares it with reference.wav. Build from the repository root. See ../README.md.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates cmake g++ git make && rm -rf /var/lib/apt/lists/*
# mGBA 0.10.5, the commit that the environment uses
RUN git init -q /mgba && cd /mgba && git fetch -q --depth 1 https://github.com/mgba-emu/mgba.git 26b7884bc25a5933960f3cdcd98bac1ae14d42e2 && git checkout -q --detach FETCH_HEAD
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/recording/ /recording/
RUN cmake -S /recording -B /build -DCMAKE_BUILD_TYPE=Release -DMGBA_SOURCE=/mgba && cmake --build /build --target record --parallel 2
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/task/verifier/reference.wav /
CMD ["python", "/recording/compare.py", "/build/record", "/dendrology_battle.gba", "/reference.wav"]
