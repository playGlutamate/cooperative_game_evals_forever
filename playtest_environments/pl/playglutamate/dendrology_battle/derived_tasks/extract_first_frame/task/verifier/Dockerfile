FROM python:3.12-slim
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
COPY interfaces/ /app/interfaces/
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame/task/rom.sha256 /app/
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_first_frame/task/verifier/ /app/
CMD ["python", "/app/grade.py"]
