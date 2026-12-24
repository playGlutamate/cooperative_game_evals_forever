# Publishing playtester on PyPI

For the owner. Nothing is published until step 4 of `Each time`. On PyPI the package is called **`cooperative-game-evals-forever`**. The
command and the Python module that it brings are called `playtester`:

```bash
uv tool install "cooperative-game-evals-forever[claude]"            # then: playtester run
uvx --from cooperative-game-evals-forever playtester --version      # uvx needs --from, since the two names differ
```

Nobody had the name on PyPI or TestPyPI on 24 December 2026. The steps below do not reserve it: only the first upload does.

## Once: tell PyPI and GitHub to trust each other (about ten minutes)

1. On <https://pypi.org/account/register/>, make an account, confirm the email address and switch on two-factor authentication.
2. Open <https://pypi.org/manage/account/publishing/>. Under **Add a new pending publisher**, choose the tab **GitHub** and fill in
   these five fields exactly:

   | Field | Value |
   |---|---|
   | PyPI Project Name | `cooperative-game-evals-forever` |
   | Owner | `playGlutamate` |
   | Repository name | `cooperative_game_evals_forever` |
   | Workflow name | `playtester-release.yml` |
   | Environment name | `pypi` |

   The project's name has hyphens, the repository's has underscores. Press **Add**.
3. On GitHub, open <https://github.com/playGlutamate/cooperative_game_evals_forever/settings/environments>. Press **New environment**,
   name it `pypi`, tick **Required reviewers** and add yourself. Under **Deployment branches and tags**, choose **Selected branches and
   tags** and add `main`. Save.

No password or token is copied anywhere.

For a rehearsal, which is optional, do 1 and 2 on <https://test.pypi.org> as well, which needs an account of its own, with the
environment name `testpypi`, and make a second environment `testpypi` in 3, with `main` allowed and without a reviewer.

## Each time

1. `__version__` in `playtester/__init__.py` says which version it will be. It is `0.1.0` now. A version that is on PyPI can never be
   replaced, only followed by a higher one. Merge the change into main.
2. Rehearse, if you like: **Actions > Publish playtester > Run workflow**, branch `main`, where `testpypi`. Then:

   ```bash
   uvx --index https://test.pypi.org/simple/ --index-strategy unsafe-best-match --from cooperative-game-evals-forever playtester --version
   ```

3. Run the workflow with `pypi`. It builds the package, installs it in clean environments with pip, uv and uvx, runs its tests, and
   then waits for you.
4. Press **Review deployments**, tick `pypi`, and press **Approve and deploy**. This publishes. A minute later the two commands at the
   top work for everybody.
5. If you like, make a GitHub release with the tag `playtester-v0.1.0`.

## After the first time: the short name on all pages

The page on PyPI has the short name from the start: `pyproject.toml` puts it there when the package is built. Until the first upload, every other page and every message installs from GitHub's address, because a name that nobody has uploaded yet could be taken by
somebody else. That address goes on working. To change all of it to the short name, on Linux or in Git Bash:

```bash
grep -rlF " @ git+https://" playtester --include=*.md --include=*.yml |
  xargs perl -pi -e 's| @ git\+https://[^"]*||g'
perl -pi -e 's|^ADDRESS = .*|ADDRESS = ""|' playtester/install.py
uv run pytest tests/playtester/test_texts.py
```

The test names every text that still says the wrong thing. Publish this as the next version.
