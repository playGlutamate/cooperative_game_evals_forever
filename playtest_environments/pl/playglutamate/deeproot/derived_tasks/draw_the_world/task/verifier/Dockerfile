FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
# NumPy for both kinds of processor, fetched by Docker itself, so that no build step needs a network.
ADD --checksum=sha256:704d819265e5d1064d932968e9ee85fff2103ccc78c05b878c06943ba27b8507 https://files.pythonhosted.org/packages/99/61/522b973ba38987b22a4a71beaed2ea6ac9fd4f687baaa2bc9a45100625e0/numpy-2.5.5-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl /wheels/
ADD --checksum=sha256:a0750f2156d53446caca85663d0b65d67214e1664b9050454a731ea1418d176a https://files.pythonhosted.org/packages/c2/22/82184e9a5b50a4a298e9f8fe0bd8cfc483672dbfea8a3b57c78e2376b139/numpy-2.5.5-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl /wheels/
RUN pip install --no-cache-dir --no-index --find-links /wheels numpy && rm -r /wheels

FROM base
# Submitted code only ever runs inside /jail: a second root filesystem without the rule, the hidden files or /verdict.
COPY --from=base / /jail/
RUN find /jail -xdev -perm /6000 -exec chmod a-s {} + && chmod 755 /jail && chmod -R go-w /jail/tmp /jail/var/tmp /jail/run
COPY interfaces /verifier/interfaces
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/task/verifier/run_painter.py /jail/run_painter.py
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/task/verifier/*.py playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/task/verifier/blocks.json /verifier/
COPY playtest_environments/pl/playglutamate/deeproot/derived_tasks/draw_the_world/task/verifier/hidden/ /verifier/hidden/
RUN chmod 700 /verifier
WORKDIR /verifier
CMD ["python", "verify.py"]
