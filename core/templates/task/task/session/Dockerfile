FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY core/__init__.py core/session.py core/
COPY playtest_environments/xxshardxx/xxownerxx/xxgamexx/environment ./
COPY playtest_environments/xxshardxx/xxownerxx/xxgamexx/derived_tasks/xxtaskxx/task/shared playtest_environments/xxshardxx/xxownerxx/xxgamexx/derived_tasks/xxtaskxx/task/session ./
USER nobody
CMD ["python", "xxtaskxx_session.py"]
