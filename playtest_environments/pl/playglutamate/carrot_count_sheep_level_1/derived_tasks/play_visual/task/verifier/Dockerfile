FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/levels/ levels/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep/ carrot_count_sheep/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/task/play_visual_game.py playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/task/verifier/verify.py ./
CMD ["python", "verify.py"]
