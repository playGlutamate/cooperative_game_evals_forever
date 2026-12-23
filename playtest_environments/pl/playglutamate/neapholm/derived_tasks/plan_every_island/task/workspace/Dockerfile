FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
# Only the rules: no pictures, no tests and none of our players.
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/text.py neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island/task/workspace/planner planner
