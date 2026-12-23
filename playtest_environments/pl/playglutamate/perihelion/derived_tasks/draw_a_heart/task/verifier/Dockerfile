FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/perihelion/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/perihelion/environment/perihelion/ perihelion/
COPY playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/task/workspace/measure.py playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/task/workspace/picture.py playtest_environments/pl/playglutamate/perihelion/derived_tasks/draw_a_heart/task/verifier/grade.py ./
CMD ["python", "grade.py"]
