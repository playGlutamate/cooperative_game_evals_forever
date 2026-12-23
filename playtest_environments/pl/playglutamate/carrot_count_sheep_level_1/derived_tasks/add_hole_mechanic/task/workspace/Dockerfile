FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends patch && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pillow==12.0.0 pytest==8.4.2
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace:/workspace/environment
WORKDIR /workspace
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment environment
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/workspace/art art
