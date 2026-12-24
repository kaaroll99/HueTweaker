import logging
from functools import lru_cache
from io import BytesIO

import discord

from constants import ACCENT_COLOR
from utils.color_format import ColorUtils, Colors, color_presets, format_colors_label
from utils.data_loader import load_json
from views.global_view import make_docs_button, make_invite_button

logger = logging.getLogger(__name__)

GRADIENTS = "Gradients"
CHRISTMAS = "Christmas"
# Seasonal section, first in the book: preset names (left out of GRADIENTS) and CSS color names.
# shortcut: hard-coded for this season, drop CHRISTMAS from book_groups after the holidays.
CHRISTMAS_GRADIENTS = ("Christmas", "Peppermint", "Snowfall", "Evergreen", "Gingerbread")
CHRISTMAS_COLORS = ("Crimson", "FireBrick", "ForestGreen", "SeaGreen", "Gold", "GoldenRod", "Snow", "Silver")

GROUP_EMOJI = {
    CHRISTMAS: "🎄", GRADIENTS: "<a:gradient:1585626343809360027>", "Red": "🟥", "Pink": "🩷", "Orange": "🟧", "Yellow": "🟨", "Purple": "🟪",
    "Green": "🟩", "Blue": "🟦", "Brown": "🟫", "White": "⬜", "Gray": "⬛",
}


@lru_cache(maxsize=1)
def color_groups() -> dict[str, list[str]]:
    return load_json("assets/css-color-groups.json")


def group_rows(group: str) -> list[tuple[str, Colors]]:
    """Return the ``(name, colors)`` rows of a group: presets, CSS colors, or both for CHRISTMAS."""
    presets = dict(color_presets().values())
    if group == GRADIENTS:
        return [(name, colors) for name, colors in presets.items() if name not in CHRISTMAS_GRADIENTS]
    css = load_json("assets/css-color-names.json")
    names = CHRISTMAS_COLORS if group == CHRISTMAS else color_groups()[group]
    solid = [(name, (int(css[name.lower()], 16), None, None)) for name in names]
    return [(name, presets[name]) for name in CHRISTMAS_GRADIENTS] + solid if group == CHRISTMAS else solid


def book_groups() -> dict[str, int]:
    """Return the dropdown groups with their sizes: Christmas, the gradient presets, then the CSS groups."""
    return {CHRISTMAS: len(CHRISTMAS_GRADIENTS) + len(CHRISTMAS_COLORS),
            GRADIENTS: len(color_presets()) - len(CHRISTMAS_GRADIENTS),
            **{group: len(names) for group, names in color_groups().items()}}


@lru_cache(maxsize=None)
def _group_png(group: str) -> bytes:
    """Return a group's PNG, rendered once per process."""
    if group in (CHRISTMAS, GRADIENTS):
        image = ColorUtils.generate_preset_book_image(group_rows(group))
    else:
        image = ColorUtils.generate_color_book_image([(name, colors[0]) for name, colors in group_rows(group)])
    return ColorUtils.to_bytes(image).getvalue()


def group_file(group: str) -> discord.File:
    return discord.File(fp=BytesIO(_group_png(group)), filename=f"colors_{group.lower()}.png")


class GroupSelect(discord.ui.ActionRow['ColorBookView']):
    def __init__(self, selected: str):
        super().__init__()
        self.children[0].options = [
            discord.SelectOption(
                label=group if group in (CHRISTMAS, GRADIENTS) else f"{group} colors",
                value=group,
                emoji=GROUP_EMOJI.get(group),
                description={CHRISTMAS: "Gradients and colors", GRADIENTS: f"{count} presets"}.get(group, f"{count} colors"),
                default=group == selected,
            )
            for group, count in book_groups().items()
        ]

    @discord.ui.select(
        placeholder="Choose a color group...",
        min_values=1,
        max_values=1,
        options=[]
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        await self.view.show_group(interaction, select.values[0])


class ColorPick(discord.ui.ActionRow['ColorBookView']):
    """Dropdown with the colors of the open group (at most 24, Discord allows 25)."""

    def __init__(self, group: str):
        super().__init__()
        self.children[0].options = [
            discord.SelectOption(label=name, value=name.lower(), description=format_colors_label(*colors)[:100])
            for name, colors in group_rows(group)
        ]

    @discord.ui.select(
        placeholder="Set one as my color...",
        min_values=1,
        max_values=1,
        options=[]
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        if not await self.view.reject_other_user(interaction):
            await self.view.on_set(interaction, select.values[0])


class ColorBookView(discord.ui.LayoutView):
    def __init__(self, messages, group: str, author_id: int | None = None, docs_page: str = "main/colors",
                 on_set=None):
        """``on_set(interaction, name)`` runs when a color is picked; without it there is no color dropdown."""
        super().__init__()
        self.msg = messages
        self.group = group
        self.author_id = author_id
        self.docs_page = docs_page
        self.on_set = on_set
        self.file = group_file(group)

        container = discord.ui.Container(accent_colour=discord.Color(ACCENT_COLOR))
        if group == CHRISTMAS:
            title = self.msg['colors_christmas_title']
        elif group == GRADIENTS:
            title = self.msg['colors_gradients_title']
        else:
            title = self.msg['colors_title'].format(group, color_groups()[group][0].lower())
        container.add_item(discord.ui.TextDisplay(title))

        gallery = discord.ui.MediaGallery()
        gallery.add_item(media="attachment://" + self.file.filename)
        container.add_item(gallery)

        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))
        container.add_item(GroupSelect(group))
        if on_set is not None:
            container.add_item(ColorPick(group))
        container.add_item(discord.ui.ActionRow(make_docs_button(self.docs_page), make_invite_button()))

        self.add_item(container)

    async def reject_other_user(self, interaction: discord.Interaction) -> bool:
        """Answer someone other than the author and return True; return False for the author."""
        if self.author_id is None or interaction.user.id == self.author_id:
            return False
        await interaction.response.send_message(self.msg['revert_not_author'], ephemeral=True)
        return True

    async def show_group(self, interaction: discord.Interaction, group: str) -> None:
        if await self.reject_other_user(interaction):
            return

        view = ColorBookView(self.msg, group, self.author_id, self.docs_page, self.on_set)
        try:
            await interaction.response.edit_message(view=view, attachments=[view.file])
        except (discord.NotFound, discord.InteractionResponded) as e:
            logger.warning("%s[%s] could not update colors view: %s", interaction.user.name, interaction.user.id, e)
