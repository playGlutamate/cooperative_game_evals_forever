FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/xxshardxx/xxownerxx/xxgamexx/environment ./
COPY playtest_environments/xxshardxx/xxownerxx/xxgamexx/derived_tasks/xxtaskxx/task/shared playtest_environments/xxshardxx/xxownerxx/xxgamexx/derived_tasks/xxtaskxx/task/verifier ./
CMD ["python", "xxtaskxx_verify.py"]
