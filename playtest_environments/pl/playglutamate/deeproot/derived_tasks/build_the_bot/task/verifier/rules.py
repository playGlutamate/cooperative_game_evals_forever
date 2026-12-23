"""What is particular to this task. The rest of the grader is the same in all Deeproot bot tasks."""

# Too large to be found by generating worlds until one looks the same.
SEEDS = (
    201_377_914_066_213, 88_120_573_390_417, 154_906_231_778_905, 27_643_810_559_326, 239_415_082_647_731,
    112_058_946_301_584, 176_332_709_415_062, 63_781_254_908_639, 215_096_437_120_858, 140_567_382_994_276,
)  # fmt: skip
SECONDS = 60.0  # for all of a bot's thinking in one game
WINS_NEEDED = 5
REWARD_WINS_ONLY = False  # the reward is the share of milestones
