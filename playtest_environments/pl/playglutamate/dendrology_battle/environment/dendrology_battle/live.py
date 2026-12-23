"""The battle at normal speed: a clock, held buttons, and a stream of pictures and sound for each player."""

from __future__ import annotations

import json
import struct
import time
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Condition

from dendrology_battle import view
from dendrology_battle.cartridge import Cartridge
from dendrology_battle.emulator import FRAME_RATE, Key
from interfaces.environment import Status

# A click can be shorter than a frame. Every press lasts at least this long, so the game always sees it.
SHORTEST_PRESS = 4
# Half a second. A page that falls further behind misses frames instead of slowing the game down.
QUEUED_FRAMES = 30
RESULT_SECONDS = 3
END = b""


class LiveGame:
    """Runs only while every player is watching, so nobody misses the start and a reload pauses the game."""

    def __init__(self, rom: Path, *, versus: bool = False, seed: int = 0) -> None:
        self.players = 2 if versus else 1
        self.versus = versus
        self._cartridge = Cartridge(rom.read_bytes())
        self._cartridge.switch_on(seed, versus=versus)
        self._cartridge.wait_for_boot()
        self._watchers: dict[int, Queue[bytes]] = {}
        self._changed = Condition()
        self._held = Key.NONE
        self._lasting: dict[Key, int] = {}
        self._public_picture = self._cartridge.emulator.picture()

    def watch(self, player: int) -> Queue[bytes]:
        """Packets for one page, `END` after the last. A new page takes the place of the player's old one."""
        self._check_player(player)
        packets: Queue[bytes] = Queue(QUEUED_FRAMES)
        with self._changed:
            if old := self._watchers.get(player):
                _offer(old, END)
            self._watchers[player] = packets
            self._changed.notify_all()
        return packets

    def leave(self, player: int, packets: Queue[bytes]) -> None:
        with self._changed:
            if self._watchers.get(player) is packets:
                del self._watchers[player]
                if player == view.PINE:
                    self._held = Key.NONE

    def hold(self, keys: Key) -> None:
        """The pine's buttons that are down now."""
        with self._changed:
            for key in keys & ~self._held:
                self._lasting[key] = SHORTEST_PRESS
            self._held = keys

    def choose(self, choice: int) -> bool:
        """The ginkgo's choice. False when it has already made one. The ROM itself refuses illegal ones."""
        with self._changed:
            if not self.versus:
                raise ValueError("there is no second player in this game")
            if not view.awaits_ginkgo(self._cartridge.block()) or self._cartridge.answer_pending():
                return False
            self._cartridge.answer(choice)
            return True

    def run(self) -> Status:
        """Plays until the battle is over and its result has been on screen for a moment."""
        due = time.monotonic()
        remaining = round(RESULT_SECONDS * FRAME_RATE)
        while remaining:
            with self._changed:
                if not self._changed.wait_for(lambda: len(self._watchers) == self.players, timeout=0.5):
                    continue
                self._frame()
                remaining -= view.is_over(self._cartridge.block())
            due = max(due + 1 / FRAME_RATE, time.monotonic() - 0.1)
            time.sleep(max(0.0, due - time.monotonic()))
        with self._changed:
            for packets in self._watchers.values():
                _offer(packets, END)
        return view.status(self._cartridge.block())

    def _frame(self) -> None:
        emulator = self._cartridge.emulator
        keys = self._held
        for key in self._lasting:
            keys |= key
        self._lasting = {key: left - 1 for key, left in self._lasting.items() if left > 1}
        emulator.set_keys(keys)
        emulator.run()
        block, picture, sound = self._cartridge.block(), emulator.picture(), emulator.sound()
        # The pine's menu shows and sounds out its choice, so the ginkgo keeps seeing the moment before.
        secret = self.versus and (view.phase(block) in view.MENUS or view.awaits_ginkgo(block))
        if not secret:
            self._public_picture = picture
        for player, packets in self._watchers.items():
            shown = view.versus_view(block, player) if self.versus else view.game_view(block)
            if secret and player == view.GINKGO:
                _offer(packets, pack(json.dumps(shown), self._public_picture, bytes(len(sound))))
            else:
                _offer(packets, pack(json.dumps(shown), picture, sound))

    def _check_player(self, player: int) -> None:
        if not 0 <= player < self.players:
            raise ValueError(f"no player {player}")


def pack(text: str, picture: bytes, sound: bytes) -> bytes:
    """Three lengths, then the view as JSON, the picture as RGB and the sound as 16-bit stereo."""
    data = text.encode()
    return struct.pack("<III", len(data), len(picture), len(sound)) + data + picture + sound


def _offer(packets: Queue[bytes], packet: bytes) -> None:
    """Never blocks the game. The end always fits: it takes the place of the oldest packet."""
    try:
        packets.put_nowait(packet)
    except Full:
        if packet is END:
            try:
                packets.get_nowait()
            except Empty:
                pass
            packets.put_nowait(END)
