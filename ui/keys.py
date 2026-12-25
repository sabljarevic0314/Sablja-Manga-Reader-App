"""Keyboard shortcuts: defaults, your changes (DB["set"]["keys"]) and key names."""

from storage import S

ACTIONS = {                      # id: (label, default key)
    "next": ("Next chapter", "N"),
    "prev": ("Previous chapter", "P"),
    "chapters": ("Chapter list", "C"),
    "love": ("Love this spread", "L"),
    "auto": ("Auto-scroll on / off", "A"),
    "slower": ("Auto-scroll slower", ","),
    "faster": ("Auto-scroll faster", "."),
    "enhance": ("Image enhancement", "E"),
    "bar": ("Hide / show the reader bar", "H"),
    "zoom_in": ("Zoom in", "="),
    "zoom_out": ("Zoom out", "-"),
    "full": ("Full screen", "F11"),
}
ALIASES = {"Comma": ",", "Period": ".", "Equal": "=", "+": "=", "Numpad Add": "=", "Minus": "-", "Numpad Subtract": "-",
           "Bracket Left": "[", "Bracket Right": "]"}
FIXED = {"Escape", "Enter", "Numpad Enter", "Tab", " ", "Arrow Up", "Arrow Down", "Arrow Left", "Arrow Right", "Page Up",
         "Page Down", "Backspace"}


def norm(k):
    k = ALIASES.get(k, k)
    return k.upper() if len(k) == 1 else k


def is_modifier(k):
    return k.split(" ")[0] in ("Shift", "Control", "Alt", "Meta", "Caps", "Fn", "Num")


def key_for(action):
    return (S("keys") or {}).get(action) or ACTIONS[action][1]


def action_for(k):
    k = norm(k)
    return next((a for a in ACTIONS if key_for(a) == k), None)
