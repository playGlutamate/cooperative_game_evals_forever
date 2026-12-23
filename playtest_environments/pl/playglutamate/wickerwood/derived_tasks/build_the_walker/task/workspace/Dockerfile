FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
# Only the rules: no recorded runs, no tests and none of our players.
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/__init__.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/cards.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/engine.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/text.py wickerwood/
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/task/shared/watching.py watching.py
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/build_the_walker/task/workspace/bot bot
