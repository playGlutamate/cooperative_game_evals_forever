FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood wickerwood
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/task/shared playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/task/session ./
USER nobody
CMD ["python", "through_the_wood_session.py"]
