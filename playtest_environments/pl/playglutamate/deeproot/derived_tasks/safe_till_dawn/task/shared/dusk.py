"""The evening that a fight for one night begins with, for the grader and for the agent's own trials."""

from deeproot.engine import Game

DUSK, DAWN = 340, 760  # the first and the last step. At step 360 it gets dark
SECONDS = 20.0  # for all of a bot's thinking in one night


def begin(seed):
    """The bot stands beside the sapling with a stone pick, twenty steps before dark."""
    game = Game(seed)
    game.step_count = DUSK
    game.players[0].inventory = {"stone_pick": 1}
    return game


def over(game):
    return game.status != "playing" or game.step_count >= DAWN


def strikes(game):
    """Who has just hurt the bot, and from where: a sentence for each blow of the last step."""
    p, told = game.players[0], []
    for event in game.events:
        if event["kind"] != "hurt":
            continue
        close = [
            m
            for m in game.mobs
            if m.kind == event["by"] and m.act == "attack" and abs(m.x - p.x) + abs(m.z - p.z) <= 1
        ]
        where = "".join(
            f", which stood {abs(m.x - p.x) + abs(m.z - p.z)} beside and {m.y - p.y} above the bot's feet"
            for m in close[:1]
        )
        told.append(f"hurt by a {event['by']}{where}. Health {p.health}")
    return told
