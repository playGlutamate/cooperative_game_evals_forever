FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/perihelion/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/perihelion/environment/perihelion/ perihelion/
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet/task/verifier/dark_planet.json playtest_environments/pl/playglutamate/perihelion/derived_tasks/dark_planet/task/verifier/dark_planet_verify.py ./
CMD ["python", "dark_planet_verify.py"]
