FROM python:3.12-slim
RUN pip install --no-cache-dir numpy==2.5.0 pillow==13.0.0
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet/task/workspace/system.json playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet/task/workspace/flights.json playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet/task/workspace/flights.png /workspace/
