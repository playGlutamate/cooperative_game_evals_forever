"""What code can measure about a film. These classes are the JSON that `playtester watch --json` prints.

Times are seconds from the start of the film. Shares go from 0 to 1. A value that nobody could measure is
None. `playtester-film/1` keeps the name and the meaning of what is here. New fields can appear at any time.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from playtester.agents.interface import JsonObject

SCHEMA = "playtester-film/1"

# One entry for each measure, beside the numbers, so that nobody reads more into them than is there.
DOES_NOT_TELL = {
    "all": "None of this is a measure of fun, of how cute a film is, or of how many people will like it.",
    "motion.first_movement_at": "Whether the movement catches the eye. A fade, a flicker or a new caption "
    "counts as movement too.",
    "motion.still": "Whether standing still is wrong. A pause before a joke is still, as a frozen film is.",
    "motion.mean": "What moves. A camera that pans over an empty field moves more than a face that cries.",
    "timeline": "Whether a colour or a rhythm is pleasant, or whether anything can be read.",
    "cuts": "Whether a cut works. Slow cross-fades are missed, as is a cut between two pictures that "
    "look much alike or right beside fast movement. A very fast swing of the camera can be taken for a cut.",
    "loop": "Whether the story comes round, or whether the movement goes on in the same direction. It "
    "compares only the last picture with the first, and the last tenth of a second of sound with the first.",
    "sound.loudness": "Whether the mix is good. A voice under loud music can measure like a clear one.",
    "sound.silences": "Whether the silence is meant.",
    "sound.on_movement": "Whether a sound fits what is seen, or belongs to it. Compare it with `by_chance`: "
    "in a film full of movement every sound lands on some. Beats of the music count as sounds too.",
    "covered": "What is covered. Nobody has looked for faces or words there: look at the contact sheets.",
}


@dataclass(frozen=True, slots=True)
class File:
    name: str
    bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class Video:
    width: int  # as it is shown, after a rotation that the file asks for
    height: int
    seconds: float
    fps: float
    frames: int
    codec: str
    pixel_format: str


@dataclass(frozen=True, slots=True)
class Span:
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Motion:
    first_movement_at: float | None  # when the picture first differs from the first one. None: never
    first_big_movement_at: float | None  # the same, for a large part of the picture
    still: tuple[Span, ...]  # where nothing moves for half a second or longer
    share_still: float  # of the film, that lies in these spans
    mean: float  # the share of the picture that changes from one picture to the next


@dataclass(frozen=True, slots=True)
class Moment:
    """The mean of a short stretch that starts at `at`."""

    at: float
    movement: float  # the share of the picture that changes from one picture to the next
    brightness: float  # 0 is black, 1 is white
    colourfulness: float  # 0 is grey, 1 is a pure colour everywhere
    colour: str  # the mean colour, as #rrggbb


@dataclass(frozen=True, slots=True)
class Cut:
    at: float
    strength: float  # how much the picture changes: 1 is from black to white


@dataclass(frozen=True, slots=True)
class Loop:
    """What happens when the film starts again after its last picture."""

    changes: float  # the share of the picture that changes from the last to the first
    usual_step: (
        float | None
    )  # the same between two pictures of this film, in the middle case. None: it never moves
    ratio: float | None  # `changes` in usual steps: about 1 or less cannot be told from ordinary movement
    level_change_db: float | None  # how much louder the start is than the end. None: no sound


@dataclass(frozen=True, slots=True)
class Sound:
    codec: str
    channels: int
    sample_rate: int
    integrated_lufs: float | None  # EBU R 128. None: silent, or shorter than 0.4 s
    loudness_range_lu: float | None
    true_peak_dbtp: float | None  # above 0 it distorts
    silences: tuple[Span, ...]
    share_silent: float
    onsets: tuple[float, ...]  # when a sound begins, or suddenly gets louder
    on_movement: (
        float | None
    )  # the share of the onsets where movement starts, stops or jumps at the same moment
    by_chance: float | None  # the share that sounds at random moments would reach in this film


@dataclass(frozen=True, slots=True)
class Area:
    """A part of the picture that the caller says is covered, for example by the buttons of an app."""

    name: str
    share_of_picture: float
    share_of_movement: float | None  # how much of all that moves is here
    share_of_detail: float | None  # how much of all edges is here: outlines, letters, texture


@dataclass(frozen=True, slots=True)
class Tile:
    number: int
    at: float


@dataclass(frozen=True, slots=True)
class Sheet:
    file: str
    tiles: tuple[Tile, ...]


@dataclass(frozen=True, slots=True)
class Facts:
    file: File
    video: Video
    motion: Motion
    timeline: tuple[Moment, ...]
    cuts: tuple[Cut, ...]
    loop: Loop
    sound: Sound | None  # None: the file has no sound at all
    covered: tuple[Area, ...] = ()  # one for each name, and `all` for them together if there are several
    sheets: tuple[Sheet, ...] = ()
    schema: str = SCHEMA
    does_not_tell: dict[str, str] = field(default_factory=lambda: dict(DOES_NOT_TELL))

    def to_json(self) -> JsonObject:
        made = asdict(self)
        return {"schema": made.pop("schema"), **made}
