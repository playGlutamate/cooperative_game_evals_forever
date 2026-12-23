FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends binutils-arm-none-eabi gcc-arm-none-eabi && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pillow==13.0.0 numpy==2.5.5 capstone==5.0.9
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba /workspace/
