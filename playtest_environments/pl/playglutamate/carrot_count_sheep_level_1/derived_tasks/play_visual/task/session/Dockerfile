FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /app
COPY interfaces/ interfaces/
COPY core/__init__.py core/session.py core/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/ assets/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep/ carrot_count_sheep/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/task/play_visual_game.py playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/task/session/session.py ./
CMD ["python", "session.py"]
