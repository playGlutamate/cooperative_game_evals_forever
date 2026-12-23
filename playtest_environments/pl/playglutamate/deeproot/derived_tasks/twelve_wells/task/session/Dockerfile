FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/task/shared/twelve_wells_rules.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/task/session/twelve_wells_session.py ./
USER nobody
CMD ["python", "twelve_wells_session.py"]
