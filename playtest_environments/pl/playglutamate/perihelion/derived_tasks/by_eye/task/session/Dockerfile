FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /app
COPY interfaces/ interfaces/
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/perihelion/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/perihelion/environment/perihelion/ perihelion/
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye/task/shared/by_eye_rules.py playtest_environments/pl/playglutamate/perihelion/derived_tasks/by_eye/task/session/by_eye_session.py ./
USER nobody
CMD ["python", "by_eye_session.py"]
