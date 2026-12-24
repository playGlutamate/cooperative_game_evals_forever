FROM python:3.12-slim
RUN pip install --no-cache-dir numpy==2.5.5
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/game OPENBLAS_NUM_THREADS=1
COPY interfaces /game/interfaces
COPY playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/__init__.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/field.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/picture.py /game/evercarrot/
COPY playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/shared/trial.py /game/trial.py
COPY playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/verifier/*.py /verifier/
WORKDIR /verifier
CMD ["python", "verify.py"]
