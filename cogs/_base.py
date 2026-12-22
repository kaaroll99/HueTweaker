import logging
import random
from datetime import datetime, timedelta

import discord
from discord import app_commands
from discord.ext import commands

from utils.color_format import Colors, color_presets
from utils.color_parse import MentionedUserHasNoColor
from views.cooldown import CooldownLayout
from views.global_view import GlobalLayout, error_description

logger = logging.getLogger(__name__)


def preset_choices(current: str) -> list[app_commands.Choice[str]]:
    """Return autocomplete choices for the preset names containing ``current`` (Discord shows 25)."""
    typed = current.strip().lower()
    return [
        app_commands.Choice(name=name, value=name.lower())
        for name, _ in color_presets().values()
        if typed in name.lower()
    ][:25]


# Commands that the ``tip_*`` messages mention, e.g. "favorites add" is ``{favorites_add}`` there.
TIP_COMMANDS = ("set", "gradient", "holographic", "match", "harmony", "find", "favorites add", "history", "colors", "check")


def tip_pool(source: str, colors: Colors | None, gradients: bool) -> list[str]:
    """Return the ``tip_<key>`` keys to draw from; a key listed twice is twice as likely.

    ``source`` is the command in use, which gets no tip about itself. ``colors`` is the style just
    set or shown, None when there is none. ``gradients``: the server has gradient role colors.
    """
    pool = ["match", "match", "find", "find", "harmony", "history", "colors", "check", "random"]
    if colors is not None:
        pool += ["favorites", "favorites"]  # there is something to save
    if gradients:
        if colors is None or colors[1] is None:
            pool += ["gradient", "gradient"]
        if colors is None or colors[2] is None:
            pool.append("holographic")
    return [key for key in pool if key != source.split()[0]]


class BaseCog(commands.Cog):
    """Base of the command cogs: shared database, messages, vote checker and error replies."""

    _command_ids: dict[str, int] | None = None

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.db = bot.db
        self.msg = bot.messages
        self.votes = bot.votes

    def add_member_menu(self, name: str, callback) -> None:
        """Register a right-click menu on members (Apps → ``name``) answered by ``cog_app_command_error``.

        Context menus can't be declared inside a cog, so they are added to the tree by hand.
        """
        menu = app_commands.ContextMenu(name=name, callback=callback)
        menu.error(self.cog_app_command_error)
        # override: reloading the cog registers the menu again.
        self.bot.tree.add_command(menu, override=True)

    @staticmethod
    def remember_commands(app_commands_list: list[app_commands.AppCommand]) -> None:
        """Cache the synced command ids that ``mention`` needs."""
        BaseCog._command_ids = {cmd.name: cmd.id for cmd in app_commands_list}

    async def mention(self, name: str) -> str:
        """Return a clickable ``</name:id>`` mention, or plain text while the command ids are unknown."""
        if BaseCog._command_ids is None:
            try:
                self.remember_commands(await self.bot.tree.fetch_commands())
            except discord.HTTPException:
                return f"`/{name}`"
        command_id = BaseCog._command_ids.get(name.split()[0])
        return f"</{name}:{command_id}>" if command_id else f"`/{name}`"

    async def tip_mentions(self) -> dict[str, str]:
        """Return the command mentions that the ``tip_*`` messages are formatted with."""
        return {name.replace(" ", "_"): await self.mention(name) for name in TIP_COMMANDS}

    async def random_tip(self, interaction: discord.Interaction, source: str, colors: Colors | None = None) -> str:
        """Return a random tip about another command (see ``tip_pool``).

        Empty in a direct message, because most commands work only on a server.
        """
        if interaction.guild is None:
            return ""
        key = random.choice(tip_pool(source, colors, "ENHANCED_ROLE_COLORS" in interaction.guild.features))
        return self.msg['tip_' + key].format(**await self.tip_mentions())

    async def add_tip(
        self, interaction: discord.Interaction, text: str, source: str, colors: Colors | None = None
    ) -> str:
        """Return ``text`` with a ``random_tip`` in the line below."""
        return f"{text.rstrip()}\n{await self.random_tip(interaction, source, colors)}"

    async def handle_cooldown_error(
        self, interaction: discord.Interaction, error: app_commands.CommandOnCooldown
    ) -> None:
        retry_time = datetime.now() + timedelta(seconds=error.retry_after)
        response = self.msg["cool_down"].format(int(retry_time.timestamp()))
        view = CooldownLayout(messages=self.msg, description=response)
        if interaction.response.is_done():
            await interaction.followup.send(
                view=view, ephemeral=True, delete_after=error.retry_after
            )
        else:
            await interaction.response.send_message(
                view=view, ephemeral=True, delete_after=error.retry_after
            )

    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        """Answer cooldown and missing-permission errors of every command in the cog."""
        if isinstance(error, app_commands.CommandOnCooldown):
            await self.handle_cooldown_error(interaction, error)
        elif isinstance(error, app_commands.MissingPermissions):
            await self.handle_permission_error(interaction)

    async def handle_permission_error(self, interaction: discord.Interaction) -> None:
        view = GlobalLayout(messages=self.msg, description=self.msg["no_permissions"])
        if interaction.response.is_done():
            await interaction.followup.send(view=view, ephemeral=True)
        else:
            await interaction.response.send_message(view=view, ephemeral=True)

    def set_flow(self, source: str):
        """Return ``on_set(interaction, color, secondary=None)`` for the menus that pick a new color.

        It runs the full /set flow: access gate, preview, free limit, history and Undo.
        """
        async def on_set(interaction: discord.Interaction, color: str, secondary: str | None = None) -> None:
            await self.bot.get_cog("SetCog")._apply_color(interaction, source, color, secondary)
        return on_set

    def input_error(self, error: ValueError, key: str = "color_format") -> str:
        """Return the text for rejected color input; ``key`` is the message with the formats the command takes."""
        return self.msg["user_no_color" if isinstance(error, MentionedUserHasNoColor) else key]

    def describe_error(self, error: Exception) -> str:
        """Return the user-facing text for a failed color operation (role, Discord or other error)."""
        return error_description(self.msg, error)

    def log_command_error(self, interaction: discord.Interaction, command: str, error: Exception) -> None:
        """Log expected failures (permissions, role limit, Discord API) as warnings, the rest as critical."""
        if isinstance(error, discord.HTTPException):
            logger.warning("%s[%s] /%s raised HTTP exception: %s", interaction.user.name, interaction.user.id, command, error.text)
        elif isinstance(error, (ValueError, LookupError)) or error.__class__.__module__.startswith("utils."):
            logger.warning("%s[%s] /%s failed: %r", interaction.user.name, interaction.user.id, command, error)
        else:
            logger.critical("%s[%s] /%s raised critical exception - %r", interaction.user.name, interaction.user.id, command, error)

    @staticmethod
    async def respond(interaction: discord.Interaction, view: discord.ui.LayoutView, **kwargs) -> None:
        """Reply in whatever state the interaction is in.

        Sends the initial response, edits the deferred response (replacing any attachments), or
        sends a follow-up when the original can no longer be edited.
        """
        if not interaction.response.is_done():
            await interaction.response.send_message(view=view, ephemeral=True, **kwargs)
            return
        try:
            await interaction.edit_original_response(content=None, view=view, attachments=[], **kwargs)
        except discord.HTTPException:
            await interaction.followup.send(view=view, ephemeral=True, **kwargs)
