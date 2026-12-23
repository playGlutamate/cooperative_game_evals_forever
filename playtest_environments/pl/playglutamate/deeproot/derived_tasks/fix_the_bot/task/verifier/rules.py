"""What is particular to this task. The rest of the grader is the same in all Deeproot bot tasks."""

# Too large to be found by generating worlds until one looks the same.
SEEDS = (
    164_281_008_114_103, 84_236_500_580_224, 245_595_543_575_978, 234_971_799_150_709, 272_928_754_745_098,
    253_610_136_171_512, 38_900_920_125_300, 47_390_831_082_246, 107_274_545_532_864, 137_628_170_945_353,
    51_917_877_042_221, 46_245_254_146_638, 138_221_807_376_759, 126_245_333_095_125, 247_528_746_116_470,
    214_662_451_099_264, 185_036_192_811_919, 260_162_993_173_137, 238_130_076_493_028, 255_529_495_002_861,
)  # fmt: skip
SECONDS = 60.0  # for all of a bot's thinking in one game
WINS_NEEDED = 16
REWARD_WINS_ONLY = True  # a bot that only gets far is what the agent starts with
