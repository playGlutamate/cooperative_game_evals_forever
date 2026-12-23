FROM python:3.12-slim
# Pillow lets the agent crop and enlarge the pictures.
RUN pip install --no-cache-dir pillow==13.0.0
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/multi_view/task/workspace/images/ /workspace/images/
