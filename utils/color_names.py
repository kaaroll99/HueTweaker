"""Search colors by name across the CSS, Spanish, Portuguese and xkcd dictionaries (``/find``)."""

import difflib
import re
import unicodedata
from functools import lru_cache

from utils.data_loader import load_json

# Besides the CSS names; on equal matches the earlier file wins. Sources and licenses: assets/COLOR_NAMES.md
NAME_FILES = ("color-names-es", "color-names-pt", "color-names-xkcd")
FUZZY_CUTOFF = 0.75


def _words(text: str) -> list[str]:
    """Split into lowercase words without accents: ``"Azul-Bebê"`` -> ``["azul", "bebe"]``."""
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z]+", plain)


def _css_names() -> dict[str, str]:
    """Return the CSS names split into words (``"dark red"``), as they are spelled in the color groups."""
    spelled = {name.lower(): re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).lower()
               for names in load_json("assets/css-color-groups.json").values() for name in names}
    # The groups list only the "gray" spelling.
    spelled |= {name.replace("gray", "grey"): words.replace("gray", "grey") for name, words in spelled.items()}
    return {spelled[name]: hex_value for name, hex_value in load_json("assets/css-color-names.json").items()}


@lru_cache(maxsize=1)
def _names() -> list[tuple[str, frozenset[str], str, int]]:
    """Return ``(key, words, name, color)`` for every known name; the key is the words joined."""
    return [
        ("".join(_words(name)), frozenset(_words(name)), name, int(hex_value, 16))
        for names in (_css_names(), *(load_json(f"assets/{file}.json") for file in NAME_FILES))
        for name, hex_value in names.items()
    ]


def find_colors(query: str, limit: int = 10) -> list[tuple[str, int]]:
    """Return up to ``limit`` ``(name, color)`` matches, best first, each color once.

    The exact name comes first, then names with all the words, then names containing the text.
    Only when none of these match: similar spelling, then names equal to one of the words.
    """
    words = _words(query)
    key = "".join(words)
    if not key:
        return []

    ranked = []
    for name_key, name_words, name, color in _names():
        if name_key == key:
            rank = 0
        elif name_words.issuperset(words):
            rank = 1
        elif key in name_key:
            rank = 2
        else:
            continue
        ranked.append((rank, len(name_key), name, color))
    ranked.sort(key=lambda match: match[:2])

    if not ranked:
        close = difflib.get_close_matches(key, {name_key for name_key, *_ in _names()}, limit, FUZZY_CUTOFF)
        ranked = [(0, 0, name, color) for wanted in (*close, *words)
                  for name_key, _, name, color in _names() if name_key == wanted]

    found: dict[int, str] = {}
    for _, _, name, color in ranked:
        found.setdefault(color, name)
    return [(name, color) for color, name in found.items()][:limit]
