FROM python:3.12-slim AS judge
RUN apt-get update && apt-get install -y --no-install-recommends g++ && rm -rf /var/lib/apt/lists/*
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/task/workspace/judge.cpp /judge.cpp
RUN g++ -std=c++20 -O2 -static -o /judge /judge.cpp

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY interfaces/ interfaces/
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/carrot_count_sheep/ carrot_count_sheep/
COPY --from=judge /judge judge
COPY playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/cruel_level/task/verifier/grade.py grade.py
CMD ["python", "grade.py"]
