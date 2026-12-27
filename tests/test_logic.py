"""Offline checks of the pure logic. Run from the repository root: ``python3 -m tests.test_logic`` (or pytest)."""

import asyncio
import functools

from utils.color_format import ColorUtils, adjust_lightness, decode_slots, decode_style, gradient_suggestions, harmony_colors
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


def test_image_sizes_and_transparency():
    from io import BytesIO
    from PIL import Image
    from views.colors import _group_png, book_groups

    red, white = 0xFF0000, 0xFFFFFF
    long_nick = ColorUtils.generate_preview_image("W" * 32, red)
    previews = [ColorUtils.generate_preview_image("nick", red), ColorUtils.generate_preview_image(" ", red)]
    images = [ColorUtils.generate_color_list_image("nick", [red, (red, white)]),
              ColorUtils.generate_color_book_image([("Red", red)]),
              ColorUtils.generate_preset_book_image([("Red", (red, white, None))])]
    assert {image.width for image in [*previews, *images]} == {414}
    assert all(image.getpixel((0, 0))[3] == 0 for image in [*previews, long_nick, *images])
    # Discord shrinks an image wider than the message, and its text with it
    assert all(Image.open(BytesIO(_group_png(group))).width <= 550 for group in book_groups())
    assert long_nick.getbbox()[2] < long_nick.width  # not cut off
    # glyph edges keep the full color, only their alpha changes
    solid = ColorUtils.generate_color_list_image("nick", [red])
    assert all(r > 250 and g < 5 and b < 5 for _, (r, g, b, alpha) in solid.getcolors() if alpha > 40)


def test_preview_avatar():
    from io import BytesIO
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    import discord
    from PIL import Image
    from cogs.set import SetCog

    png = BytesIO()
    Image.new("RGB", (128, 128), (0, 0, 255)).save(png, format="PNG")

    def fetch(**cdn):
        state = SimpleNamespace(http=SimpleNamespace(get_from_cdn=AsyncMock(**cdn)))
        asset = discord.Asset(state, url="https://cdn.discordapp.com/avatars/1/a_x.gif?size=1024", key="a_x", animated=True)
        member = SimpleNamespace(id=1, name="nick", display_avatar=asset)
        return asyncio.run(SetCog._round_avatar(member)), state.http.get_from_cdn

    avatar, get = fetch(return_value=png.getvalue())
    get.assert_awaited_once_with("https://cdn.discordapp.com/avatars/1/a_x.png?size=64")  # small and static
    middle = avatar.width // 2
    assert avatar.getpixel((0, 0))[3] == 0 and avatar.getpixel((middle, middle)) == (0, 0, 255, 255)
    image = ColorUtils.generate_preview_image("W" * 32, 0xFF0000, avatar=avatar)
    assert image.getbbox()[2] < image.width  # a long nick still fits next to it

    for cdn in ({"side_effect": TimeoutError()}, {"side_effect": discord.DiscordException()}, {"return_value": b"broken"}):
        assert fetch(**cdn)[0] is None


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


def test_help_covers_every_command():
    import importlib
    from pathlib import Path
    import discord
    from discord import app_commands
    from utils.data_loader import load_yml
    from views.help import HelpSelect

    top = []
    for path in Path("cogs").glob("[!_]*.py"):
        module = importlib.import_module(f"cogs.{path.stem}")
        for cls in vars(module).values():
            if isinstance(cls, type) and cls.__module__ == module.__name__:
                top += getattr(cls, "__cog_app_commands__", [])
    leaves = [leaf for cmd in top for leaf in (cmd.commands if isinstance(cmd, app_commands.Group) else [cmd])]

    async def menu():
        return {option.value: option.label for option in HelpSelect({}, {}).children[0].options}

    help_data = load_yml("assets/help_commands.yml")
    assert asyncio.run(menu()) == {key: "/" + entry["name"] for key, entry in help_data.items()}
    assert {entry["name"] for entry in help_data.values()} == {leaf.qualified_name for leaf in leaves}
    assert all(Path(f"docs/commands/{entry['docs']}.md").exists() for entry in help_data.values())

    # Admin commands stay hidden from members, also in direct messages.
    hidden = {cmd.name for cmd in top if cmd.guild_only and cmd.default_permissions == discord.Permissions(administrator=True)}
    assert hidden == {"force", "setup", "refactor"}


def test_color_input_errors():
    from types import SimpleNamespace
    from cogs._base import BaseCog
    from utils.color_parse import MentionedUserHasNoColor
    from utils.data_loader import load_yml
    messages = load_yml("assets/messages.yml")
    cog = BaseCog(SimpleNamespace(db=None, messages=messages, votes=None))
    assert cog.input_error(MentionedUserHasNoColor()) == messages["user_no_color"]
    assert cog.input_error(MentionedUserHasNoColor(), "color_format_solid") == messages["user_no_color"]
    assert "sunset" in cog.input_error(ValueError())
    assert "sunset" not in cog.input_error(ValueError(), "color_format_solid")  # /check and /harmony take no presets


def test_suggested_colors_run_the_set_flow():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from cogs._base import BaseCog
    from views.match import MatchView

    async def check():
        set_cog = SimpleNamespace(_apply_color=AsyncMock())
        cog = BaseCog(SimpleNamespace(db=None, messages={}, votes=None, get_cog=lambda name: set_cog))
        view = MatchView({"revert_not_author": "no"}, "text", SimpleNamespace(filename="a.png"), [0xFF, (0xFF, 0xFF00)],
                         author_id=1, docs_page="commands/harmony", on_set=cog.set_flow("harmony"))
        solid, gradient = [item for item in view.walk_children() if getattr(item, "label", None) in ("1", "2")]

        stranger = SimpleNamespace(user=SimpleNamespace(id=2), response=SimpleNamespace(send_message=AsyncMock()))
        await solid.callback(stranger)
        assert "view" in stranger.response.send_message.await_args.kwargs and set_cog._apply_color.await_count == 0

        author = SimpleNamespace(user=SimpleNamespace(id=1))
        await solid.callback(author)
        await gradient.callback(author)
        assert [call.args for call in set_cog._apply_color.await_args_list] == [
            (author, "harmony", "0000ff", None), (author, "harmony", "0000ff", "00ff00")]

    asyncio.run(check())


def test_commands_sync_at_startup():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock, patch
    import discord
    with patch("core.utils.console_logger.setup_logger"):  # no log files from tests
        from core import bot as core_bot
    from constants import DEV_GUILD_ID

    async def synced(loads: bool, errors=(None, None)):
        sync = AsyncMock(side_effect=[error or [] for error in errors])
        bot = SimpleNamespace(load_cogs=AsyncMock(return_value=loads), tree=SimpleNamespace(sync=sync), shard_count=1,
                              remove_command=Mock(), update_stats_task=Mock())
        bot.sync_commands = lambda: core_bot.MyBot.sync_commands(bot)
        with patch.object(core_bot, "recorder", AsyncMock()), patch.object(core_bot, "logger"):
            await core_bot.MyBot.setup_hook(bot)
        return [call.kwargs["guild"] and call.kwargs["guild"].id for call in sync.await_args_list]

    assert asyncio.run(synced(True)) == [DEV_GUILD_ID, None]
    assert asyncio.run(synced(False)) == []  # a sync without a failed cog would delete its commands
    refused = discord.Forbidden(Mock(status=403, reason="Forbidden"), "no access")
    assert asyncio.run(synced(True, (refused, None))) == [DEV_GUILD_ID, None]  # the bot starts anyway


def test_message_parts_stay_apart():
    """The main message, a warning and a tip are separate displays; Undo drops the warning, not the tip."""
    import discord
    from utils.data_loader import load_yml
    from views.global_view import GlobalLayout
    from views.set import Layout

    def parts(view):
        return [item.content if isinstance(item, discord.ui.TextDisplay) else type(item).__name__ for item in view.children[0].children]

    async def check():
        messages = load_yml("assets/messages.yml")
        assert parts(GlobalLayout(messages, "Main\n\nHint\n", tip="Tip")) == [
            "Main", "Separator", "Hint", "Separator", "ActionRow", "Separator", "Tip"]
        assert parts(GlobalLayout(messages, "Main\nsame part")) == ["Main\nsame part", "Separator", "ActionRow"]
        view = Layout(messages, (0xFF, None, None), description="Main\n\nWarning", tip="Tip")
        view._set_description("Reverted")
        assert parts(view) == ["Reverted", "Separator", "ActionRow", "Separator", "Tip"]
        # Warnings are plain text: a heading or nothing, never bold.
        warn = next(text for text in messages.values() if "<a:warn:" in text)
        icon = warn[warn.index("<a:warn:"):].split(">")[0] + ">"
        assert not [key for key, text in messages.items() for line in text.splitlines() if icon in line and "**" in line]
    asyncio.run(check())


def test_dev_messages_previews():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock
    import discord
    from cogs._base import TIP_COMMANDS
    from cogs.joinListener import WELCOME_COMMANDS
    from core.utils.previews import MAX_COMPONENTS, MAX_TEXT, preview_messages
    from utils.data_loader import load_yml

    used = set()

    class Messages(dict):
        def __getitem__(self, key):
            used.add(key)
            return super().__getitem__(key)

    async def check():
        messages = Messages(load_yml("assets/messages.yml"))
        bot = SimpleNamespace(messages=messages, guilds=[1, 2], db=MagicMock(), user=None)
        role = SimpleNamespace(mention="<@&1>", name="HueTweaker")
        member = SimpleNamespace(id=1, name="kaaroll", display_name="kaaroll", mention="<@1>",
                                 guild=SimpleNamespace(id=2, me=SimpleNamespace(top_role=role)))
        commands = {name.replace(" ", "_"): f"</{name}:1234567890123456789>" for name in {*TIP_COMMANDS, *WELCOME_COMMANDS}}
        sent = preview_messages(bot, member, commands)
        # Every text is reviewed: read directly, or shown as one of all the tips.
        # The two com_* texts are on the command pages of /help, whose menu stays live in the preview.
        assert [key for key in messages if key not in used and not key.startswith("tip_")] == ["com_syntax", "com_example"]
        for view, files in sent:
            assert view.total_children_count <= MAX_COMPONENTS and view.content_length() <= MAX_TEXT
            media = {part.split("'")[0] for part in str(view.to_components()).split("attachment://")[1:]}
            assert media == {file.filename for file in files}
            texts = [item.content for item in view.walk_children() if isinstance(item, discord.ui.TextDisplay)]
            assert not any("{" in text for text in texts)  # every placeholder is filled
        assert 0 < len(preview_messages(bot, member, commands, "force")) < len(sent)
        images = preview_messages(bot, member, commands, images=True)
        assert [files[0].filename for _, files in images] == [files[0].filename for _, files in sent if files]

        # A blocked view answers with the notice and never reaches the real callback (here: deleting all roles).
        purge = preview_messages(bot, member, commands, "purge_confirm")[0][0]
        interaction = SimpleNamespace(data={}, response=SimpleNamespace(send_message=AsyncMock()), client=bot, user=member)
        button = next(item for item in purge.walk_children() if getattr(item, "label", None) == "CONFIRM")
        button._refresh_state = lambda *_: None
        button.callback = AsyncMock()
        await purge._scheduled_task(button, interaction)
        interaction.response.send_message.assert_awaited_once()
        button.callback.assert_not_awaited()
        assert bot.db.mock_calls == []
    asyncio.run(check())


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
