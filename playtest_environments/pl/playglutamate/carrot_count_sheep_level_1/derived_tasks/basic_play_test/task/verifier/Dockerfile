FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep carrot_count_sheep
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/levels levels
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/task/shared/play_limits.py playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/task/verifier/verify_play.py ./
CMD ["python", "verify_play.py"]
