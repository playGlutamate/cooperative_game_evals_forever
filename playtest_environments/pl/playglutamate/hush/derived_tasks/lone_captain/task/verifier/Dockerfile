# The same verifier as the four-player task, so that the two can be compared.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces /app/interfaces
COPY playtest_environments/pl/playglutamate/hush/environment/hush /app/hush
COPY playtest_environments/pl/playglutamate/hush/environment/levels /app/levels
COPY playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/task/shared /app/
COPY playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/task/verifier/hush_verify.py /app/
CMD ["python", "/app/hush_verify.py"]
