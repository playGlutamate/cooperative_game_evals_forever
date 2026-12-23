FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces /app/interfaces
COPY core/__init__.py core/session.py /app/core/
COPY playtest_environments/pl/playglutamate/hush/environment/hush /app/hush
COPY playtest_environments/pl/playglutamate/hush/environment/levels /app/levels
COPY playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/task/shared /app/
COPY playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/task/session/hush_session.py /app/
CMD ["python", "/app/hush_session.py"]
