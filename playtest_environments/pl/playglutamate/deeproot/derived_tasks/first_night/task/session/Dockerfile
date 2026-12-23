FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night/task/shared/night_rules.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/first_night/task/session/night_session.py ./
USER nobody
CMD ["python", "night_session.py"]
