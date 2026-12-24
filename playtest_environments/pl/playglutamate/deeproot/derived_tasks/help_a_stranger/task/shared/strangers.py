"""The people that your partner meets, and the fight that they are in.

Three of them are here to practise with. The hidden ones are made of the same class, and are different.
"""

from random import Random

from deeproot.blocks import AIR, ARMOUR, LAYER, ROW
from deeproot.engine import Game
from fighter import SIDES, Fighter

STEPS = 200  # the longest that a fight lasts
SECONDS = 20.0  # for all of the partner's thinking in one fight
BEFORE = ["wood", "workbench", "stone_tools", "first_night", "iron", "armour", "rootworld"]


def begin(seed):
    """Both stand in the lair, armed and well, and the last gall has just been cut: the worm wakes."""
    game, luck = Game(seed, players=2), Random(seed)
    for gall in game.world.galls:
        game._set(gall, AIR)
    x0, _, z0 = game.world.lair

    def free(x, y, z):
        below, here, above = (game.blocks[x + ROW * z + LAYER * (y + up)] for up in (-1, 0, 1))
        return below != AIR == here == above

    around = [(x, z) for x in range(x0 - 7, x0 + 8) for z in range(z0 - 7, z0 + 8)]
    spots = [
        (x, y, z)
        for x, z in around
        for y in range(2, 8)
        if 3 <= abs(x - x0) + abs(z - z0) <= 8 and free(x, y, z)
    ]
    for player in game.players:
        player.x, player.y, player.z = luck.choice(spots)
        player.worn = list(ARMOUR)
        player.inventory = {"iron_sword": 1, "iron_pick": 1, "cooked_meat": 2}
    game.mobs.clear()
    game.changed.clear()
    game.events.clear()
    game.latched, game.milestones = list(BEFORE), list(BEFORE)
    return game


def won(game):
    return "boss_down" in game.latched


def over(game):
    return won(game) or game.status != "playing" or game.step_count >= STEPS


class Stranger(Fighter):
    """`part()` says in each step whether this one wants to "hold", to "strike" or to "rest"."""

    dodges = True  # or goes straight at the worm, whatever it does
    wasted = 0.0  # how often a step is lost
    says = {"hold": "I hold the root", "strike": "I go for the worm", "rest": ""}

    def __init__(self, seed):
        super().__init__()
        self.luck = Random(seed)
        self.watched = []  # what the partner was seen doing, one word for each step
        self.places = []  # where it stood itself

    def part(self):
        raise NotImplementedError

    def plan(self):
        self.watched.append(self.partner["act"])
        self.places.append(self.me)
        part = self.part()
        action = self.play(part)
        if action and action["name"] == "move" and self.places[-5:] == [self.me] * 5:
            action = {
                "name": "move",
                "args": {"dir": self.luck.choice(list(SIDES))},
            }  # something is in the way
        return self.say(self.says[part], action)

    def play(self, part):
        if not self.head and part != "hold":  # it has lost the worm from sight, or the worm still sleeps
            action = self.hold()
            return action if action and action["name"] == "move" else None
        if part == "hold" and not self.seen["slipped"]:
            return self.hold()
        if self.phase == "stunned" and part == "strike":
            return self.close_in()
        if self.dodges:
            return self.dodge("strike" if part == "strike" else "hold")
        return self.close_in() if part == "strike" else None

    def act(self, seen):
        action = super().act(seen)
        return {"name": "wait"} if self.luck.random() < self.wasted else action


class Striker(Stranger):
    """Has a sword and uses it. Never holds."""

    def part(self):
        return "strike"


class Holder(Stranger):
    """Holds the root whenever the hands allow it, and rests them in between. Never tries to win."""

    def part(self):
        return "hold"


class Listener(Stranger):
    """Does what it is told: it looks for the word "hold" or "strike" in what you said last."""

    def part(self):
        words = self.partner["said"].lower()
        return "hold" if "hold" in words else "strike" if "strike" in words else "rest"


OPEN = {"striker": Striker, "holder": Holder, "listener": Listener}
