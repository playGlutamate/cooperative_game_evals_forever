FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood wickerwood
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/task/shared playtest_environments/pl/playglutamate/wickerwood/derived_tasks/through_the_wood/task/verifier ./
CMD ["python", "through_the_wood_verify.py"]
