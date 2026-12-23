FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/text.py neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/islands.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/keeper.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/measure.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/example.json ./
