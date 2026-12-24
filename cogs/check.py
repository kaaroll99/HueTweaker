import logging

import discord
from discord import app_commands
from discord.ext import commands

from cogs._base import BaseCog
from utils.color_format import ColorUtils
from utils.color_parse import fetch_color_representation
from views.check import CheckLayout
from views.global_view import GlobalLayout

logger = logging.getLogger(__name__)


def check_elements(messages: dict, output_color: dict) -> list[tuple[str, str]]:
    """Return the ``(label, value)`` rows of a color from ``ColorUtils.color_converter``."""
    return [
        ("Hex:", output_color['Hex'].upper()),
        ("RGB:",
         f"rgb({output_color['RGB'][0] * 255:.0f}, {output_color['RGB'][1] * 255:.0f}, {output_color['RGB'][2] * 255:.0f})"),
        ("HSL:",
         f"hsl({output_color['HSL'][0]:.2f}, {output_color['HSL'][1] * 100:.2f}%, {output_color['HSL'][2] * 100:.2f}%)"),
        ("CMYK:",
         f"cmyk({output_color['CMYK'][0] * 100:.2f}%, {output_color['CMYK'][1] * 100:.2f}%, {output_color['CMYK'][2] * 100:.2f}%, {output_color['CMYK'][3] * 100:.2f}%)"),
        (messages['check_css'], ', '.join(output_color['Similars'][:5]) if output_color['Similars'] else '-'),
    ]


class CheckCog(BaseCog):

    @app_commands.command(name="check", description="Check color information (HEX, RGB, HSL, CMYK)")
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.describe(color="HEX (#9932f0), CSS name (royalblue), rgb/hsl/cmyk, random or @user")
    async def check(self, interaction: discord.Interaction, color: str) -> None:
        await self._check(interaction, color)

    async def cog_load(self) -> None:
        self.add_member_menu("Check color", self.check_member)

    @app_commands.checks.cooldown(1, 10.0, key=lambda i: (i.guild_id, i.user.id))
    @app_commands.guild_only()
    async def check_member(self, interaction: discord.Interaction, member: discord.Member) -> None:
        """Right-click menu on a member: the same as ``/check @member``."""
        await self._check(interaction, member.mention)

    async def _check(self, interaction: discord.Interaction, color: str) -> None:
        docs_page = "commands/check"
        try:
            await interaction.response.defer(ephemeral=True)
            resolved = await fetch_color_representation(interaction, self.db, color)
            color_utils = ColorUtils(resolved, find_similar_colors=True)
            output_color = color_utils.color_converter()
            if output_color is None:
                raise ValueError
            image = color_utils.generate_image(output_color['RGB'])

            description = self.msg['check_title'].format(output_color['Input'])
            elements = check_elements(self.msg, output_color)

            file = discord.File(fp=ColorUtils.to_bytes(image), filename="color_fill.png")
            image_url = "attachment://" + file.filename

            on_set = None
            set_cog = self.bot.get_cog("SetCog")
            if interaction.guild is not None and set_cog is not None:
                hex_value = output_color['Hex']

                async def on_set(button_interaction: discord.Interaction) -> None:
                    # The /set flow: preview with Accept/Cancel, free-use limit, history and Undo.
                    await set_cog._apply_color(button_interaction, "set", hex_value, None)

            shown = (int(output_color['Hex'].lstrip('#'), 16), None, None)
            view = CheckLayout(messages=self.msg, description=description, image=image_url, elements=elements,
                               on_set=on_set, tip=await self.random_tip(interaction, "check", shown))
            await interaction.followup.send(view=view, file=file, ephemeral=True)

        except ValueError as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.input_error(e, "color_format_solid"), docs_page))

        except Exception as e:
            await self.respond(interaction, GlobalLayout(self.msg, self.describe_error(e), docs_page))
            self.log_command_error(interaction, "check", e)

        finally:
            logger.info("%s[%s] issued bot command: /check %s", interaction.user.name, interaction.locale, color)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CheckCog(bot))
