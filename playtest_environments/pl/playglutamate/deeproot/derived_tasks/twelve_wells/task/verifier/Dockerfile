FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/task/shared/twelve_wells_rules.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/task/verifier/twelve_wells_verify.py ./
CMD ["python", "twelve_wells_verify.py"]
