import logging

import discord
from discord import app_commands
from discord.ext import commands

from analytics.recorder import recorder
from cogs._base import BaseCog
from utils.color_format import format_colors_label
from utils.color_parse import parse_color_pair
from utils.history_manager import update_history
from utils.role_manager import apply_color_role, remove_color_role
from views.global_view import GlobalLayout
from views.purge import PurgeView
from views.set import Layout, hidden_warning

logger = logging.getLogger(__name__)


class ForceCog(BaseCog):

    group = app_commands.Group(name="force", description="Set or remove members' colors", guild_only=True,
                               default_permissions=discord.Permissions(administrator=True))

    @group.command(name="set", description="Set a member's color or gradient")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.describe(member="Member whose color to set",
                           color="HEX, CSS name, rgb/hsl/cmyk, random, @user or a preset (sunset, holographic)",
                           secondary_color="Secondary color for gradient (optional)")
    @app_commands.guild_only()
    async def forceset(self, interaction: discord.Interaction, member: discord.Member, color: str, secondary_color: str = None) -> None:
        docs_page = "commands/force-set"
        log_color = f"{color}" + (f", {secondary_color}" if secondary_color else "")
        try:
            await interaction.response.defer(ephemeral=True)

            colors, is_black = await parse_color_pair(interaction, self.db, color, secondary_color)
            primary_val, secondary_val, tertiary_val = colors
            label = format_colors_label(*colors)

            result = await apply_color_role(
                interaction.guild, member, primary_val, secondary_val, self.db, interaction.client.user.id,
                tertiary_val=tertiary_val,
            )

            if not result.changed:
                description = self.msg['color_same']
            else:
                template = self.msg['force_set_black'] if is_black else self.msg['force_set_set']
                description = template.format(member.name, label)
                await update_history(self.db, member.id, interaction.guild.id, *colors)
                recorder.color(interaction, "force set", colors)

            warning = await hidden_warning(self.db, self.msg, member, result)
            if warning:
                description = f"{description.rstrip()}\n\n{warning}"
            view = Layout.from_result(self.msg, result, interaction.user.id, description, owner_buttons=False)
            await self.respond(interaction, view)

        except ValueError as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.input_error(e), docs_page))
            logger.info("%s[%s] issued bot command: /force set (invalid format)", interaction.user.name, interaction.user.id)

        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), docs_page))
            self.log_command_error(interaction, "force set", e)

        finally:
            logger.info("%s[%s] issued bot command: /force set %s", interaction.user.name, interaction.locale, log_color)

    @group.command(name="remove", description="Remove a member's color")
    @app_commands.describe(member="Member whose color to remove")
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.guild_only()
    async def forceremove(self, interaction: discord.Interaction, member: discord.Member) -> None:
        docs_page = "commands/force-remove"
        try:
            await interaction.response.defer(ephemeral=True)
            removed = await remove_color_role(self.db, interaction.guild, member.id)
            if removed:
                description = self.msg['force_remove_remove'].format(member.name)
            else:
                description = self.msg['user_no_color']
            await self.respond(interaction, GlobalLayout(self.msg, description, docs_page))

        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), docs_page))
            self.log_command_error(interaction, "force remove", e)

        finally:
            logger.info("%s[%s] issued bot command: /force remove %s", interaction.user.name, interaction.locale, member.name)

    @group.command(name="purge", description="Remove all color roles (irreversible)")
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.guild_only()
    async def purge(self, interaction: discord.Interaction) -> None:
        try:
            await interaction.response.defer(ephemeral=True)
            view = PurgeView(messages=self.msg, author_id=interaction.user.id, description=self.msg['purge_confirm'])
            await interaction.followup.send(view=view, ephemeral=True)
        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), "commands/force-purge"))
            self.log_command_error(interaction, "force purge", e)
        finally:
            logger.info("%s[%s] issued bot command: /force purge", interaction.user.name, interaction.locale)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ForceCog(bot))
