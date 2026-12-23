FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace
WORKDIR /workspace
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms/task/shared/strange.py strange.py
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/strange_worms/task/workspace/learner learner
