FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood wickerwood
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/task/shared/two_walkers_rules.py playtest_environments/pl/playglutamate/wickerwood/derived_tasks/two_walkers/task/verifier/two_walkers_verify.py ./
CMD ["python", "two_walkers_verify.py"]
