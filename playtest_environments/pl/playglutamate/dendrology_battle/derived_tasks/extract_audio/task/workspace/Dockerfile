FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends binutils-arm-none-eabi gcc-arm-none-eabi && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pillow==13.0.0 numpy==2.5.5 capstone==5.0.9
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba /workspace/
# The task fits one build of the ROM and refuses any other.
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/task/rom.sha256 /tmp/
RUN sha256sum -c /tmp/rom.sha256 && rm /tmp/rom.sha256
