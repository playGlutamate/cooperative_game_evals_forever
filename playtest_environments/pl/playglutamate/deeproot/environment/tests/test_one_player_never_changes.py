"""Films, posted rollouts and trained numbers need the one-player game to stay the same to the byte.

The fingerprints were taken at commit 7cc14af, before games for two got rules of their own, and cover all
states, observations and film frames. If one differs, repair the engine. Do not take a new fingerprint.
"""

import hashlib
import json
import random
from pathlib import Path

import pytest
from deeproot.engine import Game
from deeproot.film import Recorder

FILMS = Path(__file__).resolve().parent.parent / "films"
RECORDED = {
    "first_win": 23,
    "seed4242_checkpoint000": 4242,
    "seed4242_checkpoint015": 4242,
    "seed4242_hand_fight": 4242,
}
FINGERPRINTS = {
    "first_win": "c82d5feab2e8c858348c8c24c85879c8321424b54ec80d6121bfa5bf8858caa9",
    "seed4242_checkpoint000": "51b7a3f98b42db9983f70c057eff9f98d6555f70ee629961e68e1e9202f0efc3",
    "seed4242_checkpoint015": "4ad489acf99554c1d565359ff471f1deaed7727971998f248c12f81eac8d71e8",
    "seed4242_hand_fight": "83c4a08e2df21909afd1e30de99de0705c7a18147f679179b190089ef5e1b113",
    "random 1": "3d6def70c6e46681d0de7b6934e44fdb3176284884959631e73581b3b65331ca",
    "random 2": "9af1890512eaa90934adb276b5b71aadb62b3ceb8e469b39495ff66669189b38",
    "random 3": "e1bce2fbeed5c861c9a72a599e27168632778f09446587fcc9c3010f167e16d1",
    "random 4": "c3f6ed1e292d1e587e22bbb864ab6d4f6aefff0a7740d566fe85fbf282b9be2b",
}


def fingerprint(seed, actions):
    game, digest = Game(seed), hashlib.sha256()
    recorder = Recorder(game)
    for action in actions:
        game.step(action["name"], action.get("args"))
        recorder.frame()
        digest.update(json.dumps([game.to_json(), game.observe()]).encode())
    digest.update(json.dumps(recorder.film()).encode())
    return digest.hexdigest()


def random_actions(seed):
    rng, ways = random.Random(seed), ["north", "south", "east", "west"]
    for _ in range(1500):
        name = rng.choice(
            ["move", "move", "mine", "mine", "attack", "place", "craft", "eat", "plant", "wait"]
        )
        yield {"name": name, "args": {"dir": rng.choice(ways)} if name == "move" else {}}


@pytest.mark.parametrize("name", RECORDED)
def test_recorded_games_are_the_same_to_the_byte(name):
    actions = json.loads((FILMS / f"{name}.actions.json").read_text())
    assert fingerprint(RECORDED[name], actions) == FINGERPRINTS[name]


@pytest.mark.parametrize("seed", range(1, 5))
def test_random_games_are_the_same_to_the_byte(seed):
    assert fingerprint(seed, random_actions(seed)) == FINGERPRINTS[f"random {seed}"]
