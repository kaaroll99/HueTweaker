import logging

import discord
from discord import app_commands
from discord.ext import commands

from cogs._base import BaseCog
from utils.color_format import ColorUtils
from utils.color_names import find_colors
from utils.color_parse import MAX_COLOR_INPUT_LEN
from views.colors import CHRISTMAS, ColorBookView
from views.global_view import GlobalLayout
from views.match import MatchView

logger = logging.getLogger(__name__)


class ColorsCog(BaseCog):

    def _set_flow(self, source: str):
        """Return ``on_set(interaction, color)`` running the full /set flow: preview, limits, history, Undo."""
        async def on_set(interaction: discord.Interaction, color: str) -> None:
            await self.bot.get_cog("SetCog")._apply_color(interaction, source, color, None)
        return on_set

    @app_commands.command(name="colors", description="Browse gradient presets and CSS color names with their HEX codes")
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    async def colors(self, interaction: discord.Interaction) -> None:
        docs_page = "commands/colors"
        try:
            await interaction.response.defer(ephemeral=True)
            on_set = self._set_flow("colors") if interaction.guild is not None else None
            view = ColorBookView(self.msg, CHRISTMAS, interaction.user.id, on_set=on_set)
            await interaction.followup.send(view=view, file=view.file, ephemeral=True)

        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), docs_page))
            self.log_command_error(interaction, "colors", e)

        finally:
            logger.info("%s[%s] issued bot command: /colors", interaction.user.name, interaction.locale)

    @app_commands.command(name="find", description="Find a color by its name, in English, Spanish or Portuguese")
    @app_commands.describe(name="Color name, e.g. blood red, lilac, rojo oscuro, azul marinho")
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.guild_only()
    async def find(self, interaction: discord.Interaction, name: app_commands.Range[str, 1, MAX_COLOR_INPUT_LEN]) -> None:
        docs_page = "commands/find"
        try:
            await interaction.response.defer(ephemeral=True)
            matches = find_colors(name)
            if not matches:
                await self.respond(interaction, GlobalLayout(self.msg, self.msg['find_none'], docs_page))
                return

            rows = [(f"{i}. {match}", color) for i, (match, color) in enumerate(matches, start=1)]
            image = ColorUtils.generate_color_book_image(rows)
            file = discord.File(fp=ColorUtils.to_bytes(image), filename="color_find.png")
            view = MatchView(self.msg, self.msg['find_title'], self.bot, file, [color for _, color in matches],
                             author_id=interaction.user.id, docs_page=docs_page, source="find",
                             on_set=self._set_flow("find"))
            await interaction.followup.send(view=view, file=file, ephemeral=True)

        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), docs_page))
            self.log_command_error(interaction, "find", e)

        finally:
            logger.info("%s[%s] issued bot command: /find %s", interaction.user.name, interaction.locale, name)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ColorsCog(bot))
