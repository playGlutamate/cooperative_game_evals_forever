FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1
COPY interfaces/ /app/interfaces/
COPY playtest_environments/pl/playglutamate/dendrology_battle/environment/rom/dendrology_battle.gba playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/task/rom.sha256 /app/
# The reference fits one build of the ROM and refuses any other.
RUN sha256sum -c rom.sha256
COPY playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/task/verifier/verify.py playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/extract_audio/task/verifier/reference.wav /app/
CMD ["python", "/app/verify.py"]
