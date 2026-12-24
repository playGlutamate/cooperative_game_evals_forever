FROM python:3.12-slim
RUN pip install --no-cache-dir numpy==2.5.5 pillow==13.0.0
# More threads than processors only slow numpy down.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace OPENBLAS_NUM_THREADS=1
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/__init__.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/field.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/picture.py evercarrot/
COPY playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/shared/trial.py playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/workspace/look.py playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/workspace/net.json ./
