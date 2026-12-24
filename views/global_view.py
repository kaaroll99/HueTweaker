import logging
import re

import discord

from constants import ACCENT_COLOR, DOCS_BASE_URL, INVITE_URL, VOTE_URL
from analytics.recorder import recorder
from utils.role_manager import ColorRoleError

logger = logging.getLogger(__name__)


async def safe_defer(interaction: discord.Interaction, **kwargs) -> bool:
    """Acknowledge a component interaction; return False if it can no longer be answered."""
    try:
        await interaction.response.defer(**kwargs)
        return True
    except discord.InteractionResponded:
        return True
    except discord.HTTPException as e:
        logger.warning("%s[%s] failed to acknowledge interaction: %s", interaction.user.name, interaction.user.id, e)
        return False


def http_error_description(messages: dict, error: discord.HTTPException) -> str:
    if error.code == 50013:
        return messages["err_50013"]
    if error.code == 670006:
        return messages["err_670006"]
    return messages["err_http"].format(error.code, error.text)


def error_description(messages: dict, error: Exception) -> str:
    """Return the user-facing text for any failure of a color operation."""
    if isinstance(error, ColorRoleError):
        return messages[error.message_key]
    if isinstance(error, discord.HTTPException):
        return http_error_description(messages, error)
    return messages["exception"]


def make_invite_button() -> discord.ui.Button:
    return discord.ui.Button(
        label="Add HueTweaker to your server",
        style=discord.ButtonStyle.link,
        emoji="<a:logo:1585611463043711017>",
        url=INVITE_URL,
    )


def make_vote_button() -> discord.ui.Button:
    return discord.ui.Button(
        label="Vote on top.gg",
        style=discord.ButtonStyle.link,
        emoji="<a:star:1585626374318858351>",
        url=VOTE_URL,
    )


def make_docs_button(page: str = "", label: str = "See documentation") -> discord.ui.Button:
    return discord.ui.Button(
        label=label,
        style=discord.ButtonStyle.link,
        emoji="<a:docs:1585626331281105008>",
        url=f"{DOCS_BASE_URL}/{page}",
    )


def style_emoji(secondary: int | None = None, tertiary: int | None = None) -> str:
    """The icon of a color style: a brush for a solid color, a roller for a gradient, sparkles for holographic."""
    if secondary is None:
        return "<a:brush:1585635302993567927>"
    return "<a:gradient:1585626343809360027>" if tertiary is None else "<a:holo:1585626350692339834>"


def make_color_button(number: int, secondary: int | None = None, tertiary: int | None = None) -> discord.ui.Button:
    """Numbered button that sets a color, with its ``style_emoji``; blurple for a gradient or holographic."""
    style = discord.ButtonStyle.secondary if secondary is None else discord.ButtonStyle.primary
    return discord.ui.Button(label=str(number), emoji=style_emoji(secondary, tertiary), style=style)


def add_text(container: discord.ui.Container, text: str, maxsplit: int = 0) -> list[discord.ui.Item]:
    """Add ``text`` with a separator at every blank line and return the added items.

    The first part is the main message, so the hints, warnings and details after it stay visually apart.
    ``maxsplit`` limits the number of separators (0 = no limit).
    """
    first, *rest = re.split(r"\n\s*\n", text.strip(), maxsplit=maxsplit)
    items = [discord.ui.TextDisplay(first)]
    for part in rest:
        items += [discord.ui.Separator(spacing=discord.SeparatorSpacing.small), discord.ui.TextDisplay(part)]
    for item in items:
        container.add_item(item)
    return items


def add_tip(container: discord.ui.Container, tip: str) -> None:
    """Add a tip at the end of the container, below the buttons."""
    if tip:
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))
        container.add_item(discord.ui.TextDisplay(tip))


class GlobalLayout(discord.ui.LayoutView):
    """Info or error message with documentation and invite buttons, and an optional tip below them."""

    def __init__(
        self,
        messages: dict,
        description: str = "",
        docs_page: str = "",
        tip: str = "",
    ):
        super().__init__()
        self.msg = messages
        self.description = description
        self.docs_page = docs_page

        container = discord.ui.Container(accent_colour=discord.Color(ACCENT_COLOR))
        add_text(container, self.description)
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))
        container.add_item(
            discord.ui.ActionRow(make_docs_button(self.docs_page), make_invite_button())
        )
        add_tip(container, tip)
        self.add_item(container)


async def reject_other_user(interaction: discord.Interaction, messages: dict, author_id: int | None,
                            key: str = "revert_not_author") -> bool:
    """Answer someone other than the author and return True; return False for the author (None = anyone may use it)."""
    if author_id is None or interaction.user.id == author_id:
        return False
    try:
        await interaction.response.send_message(view=GlobalLayout(messages, messages[key]), ephemeral=True)
    except discord.HTTPException:
        pass
    return True


class VoteLayout(discord.ui.LayoutView):
    """Asks the user to vote on top.gg to unlock a feature."""

    def __init__(self, messages: dict, description: str = "", docs_page: str = ""):
        super().__init__()
        container = discord.ui.Container(accent_colour=discord.Color(ACCENT_COLOR))
        add_text(container, description)
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))
        container.add_item(discord.ui.ActionRow(make_vote_button(), make_docs_button(docs_page)))
        self.add_item(container)


async def gradient_gate(
    messages: dict, votes, interaction: discord.Interaction, source: str, docs_page: str = "", require_vote: bool = True
) -> discord.ui.LayoutView | None:
    """Return the view to show instead of applying a gradient, or None when it is allowed.

    The server needs ``ENHANCED_ROLE_COLORS`` (Server Boost) and, with ``require_vote``, the user
    needs a top.gg vote. Every block is recorded as a ``blocked`` analytics event.
    """
    if "ENHANCED_ROLE_COLORS" not in interaction.guild.features:
        recorder.blocked(interaction, source, "gradient_unsupported")
        return GlobalLayout(messages, messages['err_670006'], docs_page)
    if require_vote and not await votes.has_voted(interaction.user.id):
        recorder.blocked(interaction, source, "vote_required")
        return VoteLayout(messages, messages['vote_gradient'], docs_page)
    return None
