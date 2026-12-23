"""Compares the four pairs, trained and untrained: `python <path to this file>`.

The 200 test worlds are for the final number. Nothing was chosen by them.
"""

from __future__ import annotations

import json
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from train_pair import STRATEGIES, TEST_SEEDS, measure, untrained  # noqa: E402


def main() -> None:
    path = HERE / "training" / "pair" / "comparison.json"
    result = {"seeds": [TEST_SEEDS[0], TEST_SEEDS[-1]], "pairs": {}, "untrained": {}}
    with Pool() as pool:
        for kind, numbers in (("pairs", None), ("untrained", untrained())):
            for strategy in STRATEGIES:
                result[kind][strategy] = measure(pool, strategy, numbers, TEST_SEEDS)
                print(kind, strategy, result[kind][strategy], flush=True)
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
