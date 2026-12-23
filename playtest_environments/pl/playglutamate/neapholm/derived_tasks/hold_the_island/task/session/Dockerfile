FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/text.py neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island/task/shared/island_rules.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/hold_the_island/task/session/island_session.py ./
USER nobody
CMD ["python", "island_session.py"]
