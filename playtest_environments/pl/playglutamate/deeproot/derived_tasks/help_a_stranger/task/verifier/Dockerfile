FROM python:3.12-slim AS game
ENV PYTHONDONTWRITEBYTECODE=1

FROM game
# Submitted code only ever runs inside /jail: a second root filesystem without the game, the strangers or /verdict.
COPY --from=game / /jail/
RUN find /jail -xdev -perm /6000 -exec chmod a-s {} + && chmod 755 /jail && chmod -R go-w /jail/tmp /jail/var/tmp /jail/run
COPY interfaces /game/interfaces
COPY playtest_environments/pl/playglutamate/deeproot/environment/deeproot /game/deeproot
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/verifier/play_bot.py /jail/play_bot.py
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/shared/fighter.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/shared/strangers.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/help_a_stranger/task/verifier/*.py /verifier/
RUN chmod 700 /verifier /game
ENV PYTHONPATH=/game
WORKDIR /verifier
CMD ["python", "verify.py"]
