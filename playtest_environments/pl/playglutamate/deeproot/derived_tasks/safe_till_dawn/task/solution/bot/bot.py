"""A small bot that hides from the husks. It digs itself in at dusk, closes the hole and waits for the sun."""


class Bot:
    def __init__(self):
        self.ground = None

    def act(self, seen):
        """Called once for each step. Returns the one thing to do now."""
        x, y, z = seen["pos"]
        if self.ground is None:
            self.ground = y

        # A husk strikes whoever is up to two blocks below its feet, through earth too. So go down three.
        if self.ground - y < 3:
            return {"name": "mine", "args": {"at": [x, y - 1, z]}}

        # Close the hole above the head.
        if self.block(seen, x, y + 2, z) == ".":
            for name in ("dirt", "stone", "sand"):
                if name in seen["inventory"]:
                    return {"name": "place", "args": {"at": [x, y + 2, z], "block": name}}

        return {"name": "wait"}

    def block(self, seen, x, y, z):
        """The letter of a block. A dot is air."""
        x0, y0, z0 = seen["blocks"]["origin"]
        wide, _, deep = seen["blocks"]["size"]
        return seen["blocks"]["cells"][(x - x0) + wide * ((z - z0) + deep * (y - y0))]
