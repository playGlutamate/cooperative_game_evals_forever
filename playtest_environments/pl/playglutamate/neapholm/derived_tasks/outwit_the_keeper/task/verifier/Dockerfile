FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/islands.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/keeper.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/workspace/measure.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/outwit_the_keeper/task/verifier/grade.py ./
CMD ["python", "grade.py"]
