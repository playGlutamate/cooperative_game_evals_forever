FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/game
COPY interfaces /game/interfaces
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm/task/shared/crawl.py /game/crawl.py
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/teach_a_worm/task/verifier/*.py /verifier/
WORKDIR /verifier
CMD ["python", "verify.py"]
