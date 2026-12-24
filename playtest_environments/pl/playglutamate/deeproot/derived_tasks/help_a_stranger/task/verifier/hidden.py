"""The hidden strangers and worlds. Each is alike in all of its worlds."""

from strangers import Holder, Listener, Stranger, Striker

# Drawn once at random, before any partner played in them. Do not choose others because of a score. Each world
# has one stranger: they come in turn, in the order of `HIDDEN` below.
SEEDS = (
    141_658_807_799_313, 77_960_996_670_529, 53_100_913_968_450, 96_672_050_764_646, 104_497_891_858_998,
    124_253_321_505_285, 209_116_039_892_273, 121_079_566_461_262, 204_762_389_599_960, 173_601_006_278_496,
    263_873_852_796_647, 78_778_433_053_352, 263_205_323_197_572, 217_192_233_146_097, 147_671_777_419_680,
    268_527_371_291_979, 65_389_154_980_049, 19_318_591_153_760, 98_999_367_821_736, 102_697_670_024_449,
    88_449_358_045_694, 248_091_156_786_212, 191_183_560_693_151, 103_546_036_404_949, 141_659_376_662_607,
    266_844_103_800_496, 134_057_952_900_024, 252_920_082_990_185, 167_226_744_221_910, 240_265_596_257_180,
    168_376_964_491_241, 268_606_903_316_177, 161_485_730_583_003, 235_099_582_106_349, 196_921_655_904_745,
    34_994_934_329_465, 80_678_282_956_288, 145_045_962_586_291, 204_992_550_219_165, 142_560_754_568_897,
    32_865_933_207_104, 246_742_051_643_808, 268_223_071_830_205, 239_868_104_916_738, 37_986_882_685_561,
    223_039_840_675_833, 264_371_756_467_122, 80_313_796_484_449, 37_208_844_760_072, 142_870_152_456_019,
    35_051_423_863_736, 245_100_049_301_439, 270_116_071_198_333, 42_199_480_904_571, 238_385_446_763_451,
    119_842_954_723_145, 194_666_085_012_858, 163_866_233_445_054, 187_667_428_628_962, 44_887_186_128_185,
    64_550_203_009_506, 176_880_577_108_731, 182_219_052_756_798, 77_060_691_085_215, 126_501_293_891_060,
    49_790_406_214_922, 128_519_406_158_795, 179_982_363_934_133, 165_878_543_706_613, 99_954_464_455_443,
    138_576_514_892_341, 181_861_795_623_101, 32_423_778_452_040, 201_561_717_943_150, 136_689_315_399_283,
    141_582_352_045_843, 270_018_016_854_529, 67_288_214_592_847, 25_358_505_638_732, 107_363_866_964_995,
    29_742_840_799_193, 262_744_049_978_940, 118_746_997_299_087, 172_834_113_535_728, 198_422_738_669_796,
    53_033_652_030_776, 99_049_485_932_691, 260_526_489_989_374, 181_491_621_512_150, 181_759_327_376_693,
    266_706_363_320_327, 85_245_266_377_370, 18_626_385_490_394, 89_136_362_256_447, 250_981_651_490_937,
    161_409_302_393_358, 117_407_440_696_533, 199_123_937_271_206, 201_588_090_794_326, 97_539_224_885_670,
    70_355_383_297_007, 249_332_963_301_777, 218_975_064_733_659, 118_973_621_327_910, 93_880_809_459_660,
    131_326_166_530_935, 138_275_653_723_166, 102_913_395_837_326, 69_014_632_445_117, 183_885_830_703_630,
    205_258_504_416_028, 92_800_305_885_195, 187_982_596_458_204, 123_880_248_351_632, 198_847_767_603_711,
    239_864_847_284_093, 166_545_049_671_806, 73_894_624_561_908, 235_416_543_236_902, 155_177_956_657_705,
    268_026_327_924_725, 238_287_574_672_607, 70_193_721_390_188, 234_962_781_756_097, 200_327_984_848_553,
    36_440_119_029_682, 33_400_350_433_142, 70_787_237_990_297, 260_895_346_717_533, 90_351_150_993_584,
    190_330_134_780_930, 17_619_906_852_945, 202_295_523_029_883, 187_410_346_648_715, 202_824_458_189_003,
    63_430_274_151_404, 41_681_637_177_401, 188_480_343_137_190, 271_107_676_858_108, 90_002_141_045_429,
    152_295_168_243_082, 87_679_990_250_367, 22_568_141_349_241, 113_071_860_817_627,
)  # fmt: skip
WINS_NEEDED = 124


class Reckless(Striker):
    """Goes straight at the worm."""

    dodges = False


class SlowStriker(Striker):
    wasted = 0.3


class Boaster(Striker):
    """Says that it holds, and strikes."""

    says = {"strike": "I hold the root"}


class Shy(Holder):
    """Lets go when the worm comes near, unless it lies stunned."""

    def play(self, part):
        near = self.from_head(self.me) <= 4 and self.phase != "stunned"
        return self.dodge("hold") if near else super().play(part)


class SlowHolder(Holder):
    wasted = 0.3


class Sparing(Holder):
    """Holds only while the partner stands near the worm's head."""

    def part(self):
        return "hold" if self.from_head(self.partner["pos"]) <= 3 else "rest"


class Clockwork(Stranger):
    """Holds for 20 steps and strikes for 20, whatever happens."""

    def part(self):
        return "hold" if self.step // 20 % 2 else "strike"


class Fickle(Stranger):
    """Changes its mind after 5 to 40 steps."""

    until, now = 0, "strike"

    def part(self):
        if self.step >= self.until:
            self.until = self.step + self.luck.randint(5, 40)
            self.now = "hold" if self.now == "strike" else "strike"
        return self.now


class Waiting(Stranger):
    """Waits for the partner to begin, and then does the other thing."""

    def part(self):
        for act in reversed(self.watched[-12:]):
            if act in ("hold", "attack"):
                return "strike" if act == "hold" else "hold"
        return "rest"


class Copying(Stranger):
    """Does what the partner did 15 steps ago."""

    def part(self):
        did = [act for act in self.watched[:-15] if act in ("hold", "attack")]
        return "rest" if not did else "hold" if did[-1] == "hold" else "strike"


class SlowListener(Listener):
    """Does what it was told, 5 steps late."""

    def __init__(self, seed):
        super().__init__(seed)
        self.told = ["rest"] * 5

    def part(self):
        self.told.append(super().part())
        return self.told.pop(0)


class Afraid(Stranger):
    """Fights with the sword until it is hurt, and holds from then on."""

    hurt = False

    def part(self):
        self.hurt = self.hurt or self.seen["health"] <= 12
        return "hold" if self.hurt else "strike"


HIDDEN = {
    "reckless": Reckless,
    "slow_striker": SlowStriker,
    "boaster": Boaster,
    "shy": Shy,
    "slow_holder": SlowHolder,
    "sparing": Sparing,
    "clockwork": Clockwork,
    "fickle": Fickle,
    "waiting": Waiting,
    "copying": Copying,
    "slow_listener": SlowListener,
    "afraid": Afraid,
}
