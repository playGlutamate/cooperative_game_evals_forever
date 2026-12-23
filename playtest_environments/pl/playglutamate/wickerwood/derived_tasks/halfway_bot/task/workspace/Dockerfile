FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
# Only the rules: no recorded runs, no tests and none of our players.
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/__init__.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/cards.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/engine.py playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/text.py wickerwood/
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/task/workspace/bot bot
# The bot gets the tables of cards and foes, because the grader has no game to import.
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood/cards.py bot/cards.py
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/task/workspace/try.py try.py
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/task/shared/watching.py playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/task/shared/halfway.py playtest_environments/pl/playglutamate/wickerwood/derived_tasks/halfway_bot/task/verifier/play_bot.py trial/
