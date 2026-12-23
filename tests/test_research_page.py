"""docs/research.md is what a researcher copies from, so its code has to run."""

import re

from core.tasks import REPO

PAGE = (REPO / "docs" / "research.md").read_text(encoding="utf-8")


def test_every_python_example_runs(capsys):
    examples = re.findall(r"^```python\n(.*?)^```$", PAGE, re.MULTILINE | re.DOTALL)
    assert examples
    for example in examples:
        exec(compile(example, "docs/research.md", "exec"), {})
        assert capsys.readouterr().out
