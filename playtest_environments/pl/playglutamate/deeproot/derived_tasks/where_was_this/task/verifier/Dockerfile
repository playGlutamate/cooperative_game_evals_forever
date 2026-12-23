FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
COPY interfaces/ /app/interfaces/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/task/verifier/grade.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/task/verifier/truth.json /app/
CMD ["python", "/app/grade.py"]
