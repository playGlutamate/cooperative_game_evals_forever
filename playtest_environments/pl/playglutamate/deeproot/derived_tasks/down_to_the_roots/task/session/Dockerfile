FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/shared/roots_rules.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/shared/first_day.json playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/session/roots_session.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/session/walker.py ./
USER nobody
CMD ["python", "roots_session.py"]
