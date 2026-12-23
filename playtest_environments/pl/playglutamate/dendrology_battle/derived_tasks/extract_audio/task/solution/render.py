"""Works out the first second of the game's sound from the ROM's bytes: python render.py rom.gba out.wav

Nothing here runs the ROM's code. It reads the tune, the instruments and the recordings from the ROM and does
the sums the game's mixer does, a block of 128 samples at a time, in the same whole-number arithmetic.
"""

from __future__ import annotations

import hashlib
import struct
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

ROM_SHA256 = "ab36c6af0e21e0524f56fffbc77d45029b6eb1f6ddfd3c9183e254f840cf488e"
CARTRIDGE = 0x0800_0000
TUNES, INSTRUMENTS = 0x0801_9318, 0x0801_AF4C
BATTLE_TUNE = 4

RATE, SAMPLES = 32_768, 32_768
BLOCK = 128  # samples mixed at a time, at half the output rate
SILENT_BLOCKS = 5  # the output buffer is played from its start, and mixing begins this far into it
MAX_VOICES = 12
ECHO_BLOCKS = 48
FULL = 65_535
ECHOED, STEADY = 1, 2  # instrument flags
PHRASE, LOOP, END, FROM = 0xFD, 0xFE, 0xFF, 0xFC  # events that are not notes


@dataclass
class Instrument:
    recording: list[int]
    loop: int
    attack: int
    decay: int
    release: int
    flags: int


@dataclass
class Voice:
    instrument: Instrument
    step: int  # 20.12 fixed point
    volume: int
    blocks_left: int  # until it is let go; 0 = never
    position: int = 0
    level: int = 0
    rising: bool = True
    released: bool = False


class Rom:
    def __init__(self, data: bytes) -> None:
        self.data = data

    def unpack(self, layout: str, address: int) -> tuple[int, ...]:
        return struct.unpack_from("<" + layout, self.data, address - CARTRIDGE)

    def instrument(self, number: int) -> Instrument:
        start, length, loop, attack, decay, release, flags = self.unpack("3I4H", INSTRUMENTS + 20 * number)
        recording = [byte - 128 for byte in self.data[start - CARTRIDGE :][:length]]
        return Instrument(recording, loop, attack, decay, release, flags)


class Tune:
    """The notes, and the settings of the echo and of the slow drift in pitch."""

    def __init__(self, rom: Rom, number: int) -> None:
        self.rom = rom
        self.event, _, self.tap1, self.tap2, self.wet, self.drift, self.air, self.air_instrument = rom.unpack(
            "IH2B2H2B", TUNES + 20 * number
        )
        self.wait = rom.unpack("B", self.event)[0]

    def voice(self, instrument: int, step: int, volume: int, length: int) -> Voice:
        sound = self.rom.instrument(instrument)
        struck = sound.attack == FULL
        return Voice(sound, step, volume, length * 8, level=FULL if struck else 0, rising=not struck)

    def background(self) -> Voice:
        return self.voice(self.air_instrument, 1 << 11, self.air, 0)

    def next_block(self) -> list[Voice]:
        """The notes that begin on this block."""
        notes = []
        while self.wait == 0:
            _, instrument, step, volume, length = self.rom.unpack("2BH2B", self.event)
            if instrument in (FROM, LOOP, END):
                raise ValueError("the first second should hold only notes")
            if instrument != PHRASE:
                notes.append(self.voice(instrument, step, volume, length))
            self.event += 6
            self.wait = self.rom.unpack("B", self.event)[0]
        self.wait -= 1
        return notes


def loudness(voice: Voice) -> int:
    """Moves the envelope on by one block and gives the volume for it."""
    sound = voice.instrument
    if voice.blocks_left:
        voice.blocks_left -= 1
        voice.released |= voice.blocks_left == 0
    if voice.released:
        voice.level = voice.level * sound.release >> 16
    elif voice.rising:
        voice.level = min(voice.level + sound.attack, FULL)
        voice.rising = voice.level < FULL
    elif sound.decay:
        voice.level = voice.level * sound.decay >> 16
    level = voice.level if sound.attack == FULL else voice.level * voice.level >> 16
    return voice.volume * level >> 16


def play(voice: Voice, step: int, volume: int, into: list[int]) -> bool:
    """Adds one block of the recording. Says whether there is more of it."""
    recording, at = voice.instrument.recording, voice.position
    end, loop = len(recording) << 12, voice.instrument.loop << 12
    for i in range(BLOCK):
        if at < end:
            into[i] += recording[at >> 12] * volume
        at += step
        if at >= end and loop:
            at -= loop
    voice.position = at
    return at < end


class Drift:
    """Two slow waves, about 2 and 3.2 seconds long, that bend the pitch a little."""

    QUARTER = (0, 25, 49, 71, 90, 106, 117, 125, 127)

    def __init__(self) -> None:
        half = self.QUARTER + self.QUARTER[-2:0:-1]
        self.sine = [*half, *(-v for v in half), 0]
        self.time = 0

    def next_block(self, depth: int) -> int:
        self.time += 1
        slow, slower = self.time, self.time * 5 >> 3
        return (self.at(slow) + self.at(slower)) * depth >> 11

    def at(self, eighths: int) -> int:
        i, part = eighths >> 3 & 31, eighths & 7
        return self.sine[i] * 8 + (self.sine[i + 1] - self.sine[i]) * part


class Echo:
    """Runs at half the mixer's rate: two delays, fed back, a little darker each time round."""

    def __init__(self, tap1: int, tap2: int) -> None:
        self.taps = tap1, tap2
        self.line = [[0] * (BLOCK // 2) for _ in range(ECHO_BLOCKS)]
        self.low = self.last = 0

    def add(self, dry: list[int], sent: list[int], wet: int) -> list[int]:
        near, far = (self.line[-tap] for tap in self.taps)
        out, kept = [], []
        for i in range(BLOCK // 2):
            first, second = sent[2 * i], sent[2 * i + 1]
            back = near[i] + (far[i] - near[i] >> 2)
            self.low += (first + second >> 4) - self.low + (back >> 1) + (back >> 3) >> 1
            kept.append(self.low)
            back = back * wet >> 5
            out += [dry[2 * i] + first + (self.last + back >> 1), dry[2 * i + 1] + second + back]
            self.last = back
        self.line = [*self.line[1:], kept]
        return out


class Output:
    """Doubles the rate and rounds to 8 bits, carrying each rounding error into the next sample."""

    def __init__(self) -> None:
        self.previous = self.error = 0

    def convert(self, mixed: list[int]) -> list[int]:
        out = []
        for sample in mixed:
            for value in (self.previous + sample >> 1, sample):
                self.error += value
                wanted = self.error >> 8
                out.append(max(-128, min(127, wanted)))
                self.error = self.error & 255 if out[-1] == wanted else 0
            self.previous = sample
        return out


def render(data: bytes) -> list[int]:
    """The signed 8-bit samples."""
    tune = Tune(Rom(data), BATTLE_TUNE)
    drift, echo, output = Drift(), Echo(tune.tap1, tune.tap2), Output()
    voices = [tune.background()]
    wet = 0
    out = [0] * (SILENT_BLOCKS * BLOCK * 2)
    while len(out) < SAMPLES:
        wet = min(wet + 4, tune.wet)
        voices += tune.next_block()
        if len(voices) > MAX_VOICES:
            raise ValueError("the game would cut a note short here")
        bend = drift.next_block(tune.drift)
        dry, sent = [0] * BLOCK, [0] * BLOCK
        sounding = []
        for voice in voices:
            volume, flags = loudness(voice), voice.instrument.flags
            more = not voice.released and voice.rising
            if volume >= 2:
                step = voice.step if flags & STEADY else voice.step + (voice.step * bend >> 14)
                more = play(voice, step, volume, sent if flags & ECHOED else dry)
            if more:
                sounding.append(voice)
        voices = sounding
        out += output.convert(echo.add(dry, sent, wet))
    return out[:SAMPLES]


def main(rom: str, wav: str) -> None:
    data = Path(rom).read_bytes()
    if hashlib.sha256(data).hexdigest() != ROM_SHA256:
        raise SystemExit("this is another ROM; the addresses above do not fit it")
    with wave.open(wav, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(1)
        file.setframerate(RATE)
        file.writeframes(bytes(sample + 128 for sample in render(data)))


if __name__ == "__main__":
    main(*sys.argv[1:])
