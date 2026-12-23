FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces interfaces
# Only the rules: no films, which record a winning run, and no tests.
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/environment/GAME.md GAME.md
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/two_bots_one_world/task/workspace/bot bot
