FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces interfaces
# Only the rules: no films, which record winning pairs, and no tests.
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/environment/GAME.md GAME.md
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/workspace/bot bot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/shared/fighter.py bot/fighter.py
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/workspace/try.py try.py
# As the grader does: how it starts a bot, which answers it understands, and how the strangers play.
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/shared/fighter.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/shared/strangers.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/verifier/play_bot.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/verifier/answers.py trial/
