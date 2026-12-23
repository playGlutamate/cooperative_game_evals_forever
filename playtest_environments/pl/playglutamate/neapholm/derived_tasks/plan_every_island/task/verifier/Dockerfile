FROM python:3.12-slim AS game
ENV PYTHONDONTWRITEBYTECODE=1

FROM game
# Submitted code only ever runs inside /jail: a second root filesystem without the game, the seeds or /verdict.
COPY --from=game / /jail/
RUN find /jail -xdev -perm /6000 -exec chmod a-s {} + && chmod 755 /jail && chmod -R go-w /jail/tmp /jail/var/tmp /jail/run
COPY interfaces /game/interfaces
COPY playtest_environments/pl/playglutamate/neapholm/environment/neapholm/__init__.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/engine.py playtest_environments/pl/playglutamate/neapholm/environment/neapholm/env.py /game/neapholm/
COPY playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island/task/verifier/jail.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island/task/verifier/hidden_islands.py playtest_environments/pl/playglutamate/neapholm/derived_tasks/plan_every_island/task/verifier/planner_verify.py /verifier/
RUN chmod 700 /verifier /game
ENV PYTHONPATH=/game
WORKDIR /verifier
CMD ["python", "planner_verify.py"]
