FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces interfaces
# Only the rules: no films, which record a winning run, and no tests.
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/environment/GAME.md GAME.md
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/workspace/bot bot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/workspace/try.py try.py
# As the grader does: how it starts a bot, which answers it understands, and what counts.
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/shared/goals.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/verifier/play_bot.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/verifier/answers.py trial/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/night_bot/task/workspace/picture.py trial/
