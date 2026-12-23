FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==2.5.0 pillow==13.0.0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace:/workspace/game
WORKDIR /workspace
COPY interfaces/ game/interfaces/
COPY playtest_environments/pl/playglutamate/perihelion/environment/levels/ game/levels/
COPY playtest_environments/pl/playglutamate/perihelion/environment/perihelion/ game/perihelion/
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/task/workspace/measure.py playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/task/workspace/picture.py ./
