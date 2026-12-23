FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/shared/roots_rules.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/shared/first_day.json playtest_environments/pl/playglutamate/deeproot/derived_tasks/down_to_the_roots/task/verifier/roots_verify.py ./
CMD ["python", "roots_verify.py"]
