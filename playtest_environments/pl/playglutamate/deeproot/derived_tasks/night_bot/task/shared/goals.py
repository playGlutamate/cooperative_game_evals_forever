"""What counts in each world, for the grader and for the agent's own trials."""

GOALS = {
    "wood": "a log",
    "workbench": "a workbench",
    "stone_tools": "a stone pick",
    "first_night": "alive at dawn",
}
DAWN = 760  # the step at which the first night ends, and the game with it
SECONDS = 30.0  # for all of a bot's thinking in one world
