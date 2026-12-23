FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace/game
WORKDIR /workspace
COPY interfaces/ game/interfaces/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep/ game/carrot_count_sheep/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/levels/ game/levels/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/task/workspace/judge.cpp judge.cpp
RUN g++ -std=c++20 -O2 -o judge judge.cpp
