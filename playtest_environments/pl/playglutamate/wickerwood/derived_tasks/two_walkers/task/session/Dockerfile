FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood wickerwood
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/task/shared/two_walkers_rules.py playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/task/session/two_walkers_session.py ./
USER nobody
CMD ["python", "two_walkers_session.py"]
