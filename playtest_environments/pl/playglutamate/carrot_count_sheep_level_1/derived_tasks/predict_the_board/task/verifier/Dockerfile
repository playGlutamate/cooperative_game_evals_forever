FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY interfaces interfaces
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep carrot_count_sheep
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board/task/shared/questions.json playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/predict_the_board/task/verifier/predict_verify.py ./
CMD ["python", "predict_verify.py"]
