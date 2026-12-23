"""What the session enforces and the verifier checks again."""

from __future__ import annotations

from deeproot.blocks import MILESTONES

SEED = 5
# The task ends here: the first dawn. A player who does nothing in this world dies in the night.
DAWN = 760
# Each counts by itself, in any order. `Game.latched` has them like that, and `Game.milestones` does not.
GOALS = MILESTONES[:4]
