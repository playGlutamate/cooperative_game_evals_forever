# Publishing playtester on PyPI

For the owner. Nothing here has been done yet, and nothing is published until step 4. The name `playtester` was free on PyPI and on
TestPyPI on 24 December 2026. Only publishing takes it: a pending publisher (step 1) does not reserve the name.

## Once: tell PyPI and GitHub to trust each other (about ten minutes)

1. On <https://pypi.org>, make an account and switch on two-factor authentication. Then open
   <https://pypi.org/manage/account/publishing/>, go to **Add a new pending publisher**, choose **GitHub** and fill in:

   | Field | Value |
   |---|---|
   | PyPI Project Name | `playtester` |
   | Owner | `playGlutamate` |
   | Repository name | `cooperative_game_evals_forever` |
   | Workflow name | `playtester-release.yml` |
   | Environment name | `pypi` |

2. For a rehearsal, do the same on <https://test.pypi.org>, which needs an account of its own, with the environment name
   `testpypi`.
3. On GitHub, open **Settings > Environments** of this repository. Make an environment `pypi`: tick **Required reviewers** and add
   yourself, and under **Deployment branches and tags** allow only `main`. Make a second one, `testpypi`, with only `main` allowed.

No password or token is copied anywhere.

## Each time

1. Set `__version__` in `playtester/__init__.py`, such as `0.1.0`, and merge that into main. A version that is on PyPI can never be
   replaced, only followed by a higher one.
2. Rehearse: **Actions > Publish playtester > Run workflow**, branch `main`, where `testpypi`. Then try it:

   ```bash
   uvx --index https://test.pypi.org/simple/ --index-strategy unsafe-best-match playtester --version
   ```

3. Run the same workflow again with `pypi`. It builds the package, installs it in clean environments with pip, uv and uvx, runs
   its tests, and then waits for you.
4. Press **Review deployments > Approve and deploy**. A minute later `uvx playtester --version` works for everybody.
5. The first time only: until now every page installs from this repository's address, because the name on PyPI was not ours. Set
   `ADDRESS = ""` in `playtester/install.py`. Then `uv run pytest tests/playtester/test_texts.py` names each text to change.
6. If you like, make a GitHub release with the tag `playtester-v0.1.0`.
