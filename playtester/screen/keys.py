"""The names of keys, the same in every engine (PROTOCOL.md), and what X and a browser call them."""

from __future__ import annotations

# name: (X keysym, KeyboardEvent.key, KeyboardEvent.code, the old keyCode that many games still read)
_NAMED: dict[str, tuple[int, str, str, int]] = {
    "up": (0xFF52, "ArrowUp", "ArrowUp", 38),
    "down": (0xFF54, "ArrowDown", "ArrowDown", 40),
    "left": (0xFF51, "ArrowLeft", "ArrowLeft", 37),
    "right": (0xFF53, "ArrowRight", "ArrowRight", 39),
    "space": (0x20, " ", "Space", 32),
    "enter": (0xFF0D, "Enter", "Enter", 13),
    "escape": (0xFF1B, "Escape", "Escape", 27),
    "tab": (0xFF09, "Tab", "Tab", 9),
    "backspace": (0xFF08, "Backspace", "Backspace", 8),
    "delete": (0xFFFF, "Delete", "Delete", 46),
    "insert": (0xFF63, "Insert", "Insert", 45),
    "home": (0xFF50, "Home", "Home", 36),
    "end": (0xFF57, "End", "End", 35),
    "page_up": (0xFF55, "PageUp", "PageUp", 33),
    "page_down": (0xFF56, "PageDown", "PageDown", 34),
    "shift": (0xFFE1, "Shift", "ShiftLeft", 16),
    "ctrl": (0xFFE3, "Control", "ControlLeft", 17),
    "alt": (0xFFE9, "Alt", "AltLeft", 18),
    "right_shift": (0xFFE2, "Shift", "ShiftRight", 16),
    "right_ctrl": (0xFFE4, "Control", "ControlRight", 17),
    "right_alt": (0xFFEA, "Alt", "AltRight", 18),
}
_MARKS: dict[str, tuple[str, int]] = {
    "-": ("Minus", 189),
    "=": ("Equal", 187),
    "[": ("BracketLeft", 219),
    "]": ("BracketRight", 221),
    "\\": ("Backslash", 220),
    ";": ("Semicolon", 186),
    "'": ("Quote", 222),
    ",": ("Comma", 188),
    ".": ("Period", 190),
    "/": ("Slash", 191),
    "`": ("Backquote", 192),
}


def _all_keys() -> dict[str, tuple[int, str, str, int]]:
    keys = dict(_NAMED)
    for letter in "abcdefghijklmnopqrstuvwxyz":
        keys[letter] = (ord(letter), letter, f"Key{letter.upper()}", ord(letter.upper()))
    for digit in "0123456789":
        keys[digit] = (ord(digit), digit, f"Digit{digit}", ord(digit))
    for mark, (code, number) in _MARKS.items():
        keys[mark] = (ord(mark), mark, code, number)
    for number in range(1, 13):
        keys[f"f{number}"] = (0xFFBD + number, f"F{number}", f"F{number}", 111 + number)
    return keys


KEYS = _all_keys()
KEYSYMS = {name: key[0] for name, key in KEYS.items()}
_ALIASES = {
    **{key[1].lower(): name for name, key in reversed(KEYS.items()) if name != "space"},
    **{key[2].lower(): name for name, key in KEYS.items()},
    **{" ": "space", "return": "enter", "esc": "escape", "control": "ctrl"},
    **{"pageup": "page_up", "pagedown": "page_down", "del": "delete", "spacebar": "space"},
    **{"left_shift": "shift", "left_ctrl": "ctrl", "left_alt": "alt", "option": "alt"},
}


def key_name(text: str) -> str | None:
    """The name of the key that was meant, or None. Other common spellings are understood."""
    lower = text.lower()
    return lower if lower in KEYS else _ALIASES.get(lower)
