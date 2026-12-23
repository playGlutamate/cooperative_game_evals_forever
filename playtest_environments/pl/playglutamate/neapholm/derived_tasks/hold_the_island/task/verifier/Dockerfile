FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island/task/shared/island_rules.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island/task/verifier/island_verify.py ./
CMD ["python", "island_verify.py"]
