"""Compares the four pairs on 200 test worlds that nothing was chosen by: `python <path to this file>`."""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from train_pair import STRATEGIES, TEST_SEEDS, measure  # noqa: E402


def main() -> None:
    path = HERE / "training" / "pair" / "comparison.json"
    rows = {}
    with Pool() as pool:
        for strategy in STRATEGIES:
            rows[strategy] = measure(pool, strategy, None, TEST_SEEDS)
            print(strategy, rows[strategy], flush=True)
            result = {"seeds": [TEST_SEEDS[0], TEST_SEEDS[-1]], "pairs": rows}
            path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
