FROM python:3.12-slim
# Enough to look closely at pictures and to work with the world as numbers.
RUN pip install --no-cache-dir pillow==13.0.0 numpy==2.5.5
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/task/workspace/photos/ /workspace/photos/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/task/workspace/map.png playtest_environments/pl/playglutamate/deeproot/derived_tasks/where_was_this/task/workspace/world.json.gz /workspace/
