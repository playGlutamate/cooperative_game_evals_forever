"""What an agent sees of this game, and what it can do. `playtester` uses this file and nothing else does.

Fill in the three places marked TODO, then run: playtester doctor
"""

from playtester import Refused


class PlaytesterGame:
    """TODO 1: tell a new player what the game is about, in a sentence or two. The agent reads this."""

    # What a player can do. `arguments` is a JSON Schema. Leave it out for an action that needs none.
    actions = [
        {
            "name": "move",
            "description": "Walk one step",
            "arguments": {
                "type": "object",
                "properties": {"direction": {"type": "string", "enum": ["up", "down", "left", "right"]}},
                "required": ["direction"],
            },
        },
        {"name": "wait", "description": "Let one turn pass"},
    ]

    def __init__(self):
        self.reset()

    def reset(self):
        """Start again. With `def reset(self, seed)`, an agent can play the same dice twice."""
        # self.game = YourGame()

    def act(self, name, arguments):
        """Do one of the actions above."""
        # TODO 2: call your game, such as
        #     if name == "move" and not self.game.move(arguments["direction"]):
        #         raise Refused("There is a wall.")
        raise Refused("playtester_game.py does not pass this on to the game yet.")

    def observe(self):
        """What a player sees now, in words."""
        # TODO 3: return {"text": self.game.as_text(), "status": "playing"}
        # `status` is playing, won, lost or over.
        raise NotImplementedError("say in playtester_game.py what a player sees")

    # For pictures, add `def screenshot(self)` that returns the bytes of a PNG.
