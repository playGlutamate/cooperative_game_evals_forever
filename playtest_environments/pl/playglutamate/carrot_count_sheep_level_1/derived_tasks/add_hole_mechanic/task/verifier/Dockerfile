FROM python:3.12-slim AS game
RUN pip install --no-cache-dir pillow==12.0.0
ENV PYTHONDONTWRITEBYTECODE=1

FROM game
# Submitted code only ever runs inside /jail: a second root filesystem without the reference or /verdict.
COPY --from=game / /jail/
RUN find /jail -xdev -perm /6000 -exec chmod a-s {} + && chmod 755 /jail && chmod -R go-w /jail/tmp /jail/var/tmp /jail/run
RUN apt-get update && apt-get install -y --no-install-recommends patch && rm -rf /var/lib/apt/lists/*
COPY interfaces /jail/game/interfaces
COPY interfaces /reference/interfaces
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment /reference/environment
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/workspace/art/hole.png /reference/environment/assets/hole.png
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/solution/holes.patch /reference/
# The reference is the shipped game plus the solution's patch. The build fails if the two drift apart.
RUN cd /reference && patch -p1 --fuzz=0 < holes.patch
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/verifier/play_cases.py /jail/play_cases.py
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/add_hole_mechanic/task/verifier/*.py /verifier/
RUN chmod 700 /verifier /reference
ENV PYTHONPATH=/reference:/reference/environment
WORKDIR /verifier
CMD ["python", "verify.py"]
