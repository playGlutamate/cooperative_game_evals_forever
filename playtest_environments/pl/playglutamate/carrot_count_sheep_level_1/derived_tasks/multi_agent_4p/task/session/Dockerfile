FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces /app/interfaces
COPY core/__init__.py core/session.py /app/core/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep /app/carrot_count_sheep
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p/task/shared /app/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_agent_4p/task/session/coop_session.py /app/
CMD ["python", "/app/coop_session.py"]
