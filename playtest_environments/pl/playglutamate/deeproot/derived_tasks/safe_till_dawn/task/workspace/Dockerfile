FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/task/workspace/bot bot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/task/workspace/try.py try.py
# As the grader does: how a night begins, how it starts a bot, and which answers it understands.
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/task/shared/dusk.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/task/verifier/play_bot.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/safe_till_dawn/task/verifier/answers.py trial/
