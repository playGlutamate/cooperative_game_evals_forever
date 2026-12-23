FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
COPY interfaces/ /app/interfaces/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep/ /app/carrot_count_sheep/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/levels/ /app/levels/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view/task/verifier/grade.py /app/grade.py
CMD ["python", "/app/grade.py"]
