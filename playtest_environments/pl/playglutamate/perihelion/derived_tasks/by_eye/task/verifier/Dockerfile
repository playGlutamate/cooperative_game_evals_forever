FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/perihelion/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/perihelion/environment/perihelion/ perihelion/
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye/task/shared/by_eye_rules.py playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye/task/verifier/by_eye_verify.py ./
CMD ["python", "by_eye_verify.py"]
