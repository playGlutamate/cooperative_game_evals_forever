FROM python:3.12-slim
# Pillow and NumPy for both kinds of processor. Docker fetches them itself, so this also builds behind a proxy whose
# certificate only the host knows. Then pip takes the one that fits, without a network.
ADD --checksum=sha256:42d63be3af4f9b951b199b0a9d23365d37ab14687e6d77b74940432c8515c4ca https://files.pythonhosted.org/packages/e6/99/fdf65cc539e266ab93546c261bdf98411fe165c6e4e13f9dbf597097192b/pillow-13.0.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl /wheels/
ADD --checksum=sha256:8bf295fe459343bc6093c8e5e0df60bfa189e0fcb775a22e2c2488fdeccc6c0d https://files.pythonhosted.org/packages/3b/bb/9e30e8ed18c20800ee327a12107d5249ad8dc444867b3adfcc21654e3c71/pillow-13.0.0-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl /wheels/
ADD --checksum=sha256:704d819265e5d1064d932968e9ee85fff2103ccc78c05b878c06943ba27b8507 https://files.pythonhosted.org/packages/99/61/522b973ba38987b22a4a71beaed2ea6ac9fd4f687baaa2bc9a45100625e0/numpy-2.5.5-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl /wheels/
ADD --checksum=sha256:a0750f2156d53446caca85663d0b65d67214e1664b9050454a731ea1418d176a https://files.pythonhosted.org/packages/c2/22/82184e9a5b50a4a298e9f8fe0bd8cfc483672dbfea8a3b57c78e2376b139/numpy-2.5.5-cp312-cp312-manylinux_2_27_aarch64.manylinux_2_28_aarch64.whl /wheels/
RUN pip install --no-cache-dir --no-index --find-links /wheels pillow numpy && rm -r /wheels
# More threads than processors only slow numpy down.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/workspace OPENBLAS_NUM_THREADS=1
WORKDIR /workspace
COPY playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/__init__.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/field.py playtest_environments/pl/playglutamate/evercarrot/environment/evercarrot/picture.py evercarrot/
COPY playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/shared/trial.py playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/workspace/look.py playtest_environments/pl/playglutamate/evercarrot/derived_tasks/grow_a_carrot/task/workspace/net.json ./
