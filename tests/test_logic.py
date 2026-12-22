"""Offline checks of the pure logic. Run from the repository root: ``python3 -m tests.test_logic`` (or pytest)."""

import asyncio
import functools

from utils.color_format import adjust_lightness, decode_slots, decode_style, gradient_suggestions, harmony_colors
from utils.color_names import find_colors
from utils.history_manager import pack_color, unpack_color
from utils.role_manager import move_roles_to_block


@functools.total_ordering
class FakeRole:
    def __init__(self, role_id: int, name: str):
        self.id, self.position, self.name = role_id, role_id, name

    def is_default(self) -> bool:
        return self.position == 0

    def __lt__(self, other):
        return (self.position, self.id) < (other.position, other.id)

    def __eq__(self, other):
        return self.id == other.id

    def __hash__(self):
        return self.id


class FakeGuild:
    async def edit_role_positions(self, payload, reason=None):
        for role, position in payload.items():
            role.position = position


def place(names: str, block: str, top_position) -> str:
    """Place the ``block`` roles below ``top_position`` (a role name, or a number) and return the new order."""
    roles = [FakeRole(i, name) for i, name in enumerate(["@everyone", *names.split()])]
    if isinstance(top_position, str):
        top_position = next(r.position for r in roles if r.name == top_position) - 1
    ids = {r.id for r in roles if r.name in block.split()}
    asyncio.run(move_roles_to_block(FakeGuild(), ids, top_position, roles=roles))
    return " ".join(r.name for r in sorted(roles) if not r.is_default())


def test_block_below_reference_stays():
    assert place("a b c1 c2 REF bot", "c1 c2", "REF") == "a b c1 c2 REF bot"


def test_block_above_reference_moves_right_below_it():
    # Switching from auto (block under the bot) to a lower custom role.
    assert place("a b c d REF c1 c2 bot", "c1 c2", "REF") == "a b c d c1 c2 REF bot"


def test_off_puts_block_at_bottom():
    assert place("a c1 b c2 bot", "c1 c2", 0) == "c1 c2 a b bot"


def test_auto_puts_block_under_bot():
    assert place("c1 a c2 b bot top", "c1 c2", "bot") == "a b c1 c2 bot top"


def test_history_pack_round_trip():
    for colors in [(0xFF0000, None, None), (0x123456, 0xABCDEF, None), (0xA9C9FF, 0xFFBBEC, 0xFFC3A0)]:
        assert unpack_color(pack_color(*colors)) == colors


def test_decode_skips_bad_values():
    assert decode_style("#ff0000") == (0xFF0000, None, None)
    assert decode_style("ff0000+00ff00") == (0xFF0000, 0x00FF00, None)
    for bad in [None, "", "zzzzzz", "ff0000+", "a+b+c+d", "ff00"]:
        assert decode_style(bad) is None
    assert decode_slots({"hex_1": "bad", "hex_3": "00ff00"}) == [(3, (0x00FF00, None, None))]
    assert decode_slots(None) == []


def test_harmony_colors():
    # red: cyan opposite, rose / orange next to it, green / blue in the triad
    assert harmony_colors(0xFF0000) == [0x00FFFF, 0xFF0080, 0xFF8000, 0x00FF00, 0x0000FF]
    assert harmony_colors(0x808080) == [0x808080] * 5


def test_adjust_lightness():
    assert adjust_lightness(0xFF0000, 0.1) == 0xFF3333
    assert adjust_lightness(0xFF0000, -0.1) == 0xCC0000
    assert adjust_lightness(0xFFFFFF, 0.1) == 0xFFFFFF
    assert adjust_lightness(0x000001, -0.1) == 0x000001  # never pure black (Discord's "no color")


def test_gradient_suggestions():
    assert gradient_suggestions(0xFF0000) == [(0xFF0000, c) for c in (0xFF0080, 0xFF8000, 0x00FFFF, 0xFF8080)]
    assert gradient_suggestions(0x808080) == [(0x808080, adjust_lightness(0x808080, 0.25))]  # gray: only the shade
    assert gradient_suggestions(0xFFFFFF) == []


def test_christmas_section_names_resolve():
    from views.colors import CHRISTMAS, CHRISTMAS_GRADIENTS, GRADIENTS, book_groups, group_rows
    christmas, gradients = group_rows(CHRISTMAS), group_rows(GRADIENTS)  # KeyError on a typo
    assert len(christmas) == book_groups()[CHRISTMAS] and len(gradients) == book_groups()[GRADIENTS]
    assert not {name for name, _ in gradients} & set(CHRISTMAS_GRADIENTS)


def test_color_book_groups_fit_a_dropdown():
    from views.colors import book_groups, group_rows
    from utils.color_parse import parse_static_style
    for group in book_groups():
        rows = group_rows(group)  # KeyError on a typo
        assert 1 <= len(rows) <= 25 and len({name for name, _ in rows}) == len(rows)
        for name, colors in rows:  # the picked value goes through the /set parser
            assert parse_static_style(name.lower())[0] == (colors if colors[0] else (1, None, None))


def test_find_colors():
    assert find_colors("AZUL-Bebê")[0][1] == 0xA2CFFE  # accents, case and separators
    assert find_colors("roxo")[0] == ("roxo", 0x800080)
    assert find_colors("azul")[0] == ("azul", 0x0000FF)  # translations before xkcd
    assert find_colors("red dark")[0][0] == "dark red"  # any word order
    assert "maroon" in dict(find_colors("marroon"))  # typo
    assert find_colors("crimson zzzz")[0][0] == "crimson"  # one known word
    assert find_colors("red")[0] == ("red", 0xFF0000) and "red" not in dict(find_colors("red")[1:])  # CSS red only
    assert ("dark red", 0x8B0000) in find_colors("red")
    assert find_colors("darkslategrey")[0] == ("dark slate grey", 0x2F4F4F)
    blues = find_colors("blue")
    assert len(blues) == 10 and len({color for _, color in blues}) == 10
    for nothing in ["", "#123", "日本", "qqqqqq"]:
        assert find_colors(nothing) == []


def test_translations_cover_every_css_color():
    from utils.data_loader import load_json
    css = set(load_json("assets/css-color-names.json").values())
    for language in ("es", "pt"):
        assert css <= set(load_json(f"assets/color-names-{language}.json").values())


def test_tips():
    from cogs._base import TIP_COMMANDS, tip_pool
    from utils.data_loader import load_yml
    messages = load_yml("assets/messages.yml")
    mentions = {name.replace(" ", "_"): name for name in TIP_COMMANDS}
    for key in tip_pool("set", None, True) + tip_pool("set", (1, None, None), True):
        assert messages[f"tip_{key}"].format(**mentions)  # KeyError on a missing tip or mention
    assert "favorites" not in tip_pool("favorites add", (1, None, None), True)  # no tip about itself
    assert "favorites" not in tip_pool("set", None, True)  # nothing to save
    assert "gradient" not in tip_pool("set", (1, None, None), False)
    assert not {"gradient", "holographic"} & set(tip_pool("set", (1, 2, 3), True))


def test_color_picker_modal():
    from core.cogs.dev import ColorPickerModal

    async def check():
        modal = ColorPickerModal()
        label = modal.to_dict()["components"][0]
        picker = label["component"]
        assert (label["type"], picker["type"]) == (18, 28)
        submitted = {"type": 18, "component": {**picker, "value": 0x5865F2}}
        modal._refresh(None, [submitted], {})
        assert modal.color.component.value == 0x5865F2
        assert ColorPickerModal().color.component.value is None  # no state shared between modals

    asyncio.run(check())


def test_overflow_menu():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    import discord
    from core.cogs.dev import DevCog, OverflowDemo

    async def check():
        row = OverflowDemo().to_components()[1]
        menu = row["components"][0]
        items = [item for group in menu["groups"] for item in group["components"]]
        assert (row["type"], menu["type"]) == (1, 25) and len(items) <= 8
        assert all(("url" in item) != ("custom_id" in item) for item in items)  # a link has no custom_id

        cog = DevCog(SimpleNamespace(messages={}, db=None))
        for custom_id, replies in [(items[0]["custom_id"], 1), ("undo", 0)]:  # ignores other components
            send = AsyncMock()
            await cog.on_interaction(SimpleNamespace(
                type=discord.InteractionType.component, data={"custom_id": custom_id},
                response=SimpleNamespace(send_message=send)))
            assert send.await_count == replies

    asyncio.run(check())


if __name__ == "__main__":
    tests = [f for name, f in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"{len(tests)} tests passed")
