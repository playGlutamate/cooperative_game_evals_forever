FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
COPY interfaces/ /app/interfaces/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong/task/verifier/grade.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/what_went_wrong/task/verifier/truth.json /app/
CMD ["python", "/app/grade.py"]
