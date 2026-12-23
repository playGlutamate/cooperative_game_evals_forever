FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/wickerwood/environment/wickerwood wickerwood
COPY playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/task/shared/fights.json playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/task/verifier/best.json playtest_environments/pl/playglutamate/wickerwood/derived_tasks/best_line/task/verifier/line_verify.py ./
CMD ["python", "line_verify.py"]
