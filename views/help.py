import logging

import discord
from discord.ext import commands

from constants import ACCENT_COLOR, BANNER_URL, DOCS_BASE_URL, SUPPORT_SERVER_URL
from views.global_view import GlobalLayout, add_text, make_invite_button

logger = logging.getLogger(__name__)


class HelpSelect(discord.ui.ActionRow['HelpView']):
    def __init__(self, help_data: dict, msg: dict):
        super().__init__()
        self.help_data = help_data
        self.msg = msg

    @discord.ui.select(
        placeholder="Choose a command",
        min_values=1,
        max_values=1,
        options=[
            discord.SelectOption(label="/help", value="help", emoji="<a:docs:1585626331281105008>"),
            discord.SelectOption(label="/set", value="set", emoji="<a:palette:1585626361652052009>"),
            discord.SelectOption(label="/gradient", value="gradient", emoji="<a:gradient:1585626343809360027>"),
            discord.SelectOption(label="/holographic", value="holographic", emoji="<a:holo:1585626350692339834>"),
            discord.SelectOption(label="/select", value="select", emoji="<a:palette:1585626361652052009>"),
            discord.SelectOption(label="/remove", value="remove", emoji="<a:trash:1585626384817201232>"),
            discord.SelectOption(label="/match", value="match", emoji="<a:avatar:1585626307566379154>"),
            discord.SelectOption(label="/harmony", value="harmony", emoji="<a:wheel:1585626390663790692>"),
            discord.SelectOption(label="/colors", value="colors", emoji="<a:book:1585626313702514810>"),
            discord.SelectOption(label="/find", value="find", emoji="<a:search:1585626368144842866>"),
            discord.SelectOption(label="/check", value="check", emoji="<a:pipette:1585626364612968583>"),
            discord.SelectOption(label="/favorites add", value="favoritesadd", emoji="<a:fav:1585626337786339358>"),
            discord.SelectOption(label="/favorites list", value="favoriteslist", emoji="<a:fav:1585626337786339358>"),
            discord.SelectOption(label="/history", value="history", emoji="<a:history:1585626347995402340>"),
            discord.SelectOption(label="/force set", value="forceset", emoji="<a:gear:1585626340797976626>"),
            discord.SelectOption(label="/force remove", value="forceremove", emoji="<a:trash:1585626384817201232>"),
            discord.SelectOption(label="/force purge", value="forcepurge", emoji="<a:trash:1585626384817201232>"),
            discord.SelectOption(label="/setup toprole", value="toprole", emoji="<a:layers:1585626353930215474>"),
            discord.SelectOption(label="/setup select", value="setupselect", emoji="<a:palette:1585626361652052009>"),
            discord.SelectOption(label="/refactor", value="refactor", emoji="<a:tag:1585626381809745961>"),
        ],
    )
    async def select_callback(self, interaction: discord.Interaction, select: discord.ui.Select):
        await self.view.on_select(interaction, select.values[0])


class HelpView(discord.ui.LayoutView):
    def __init__(
        self,
        messages: dict,
        bot: commands.Bot,
        help_data: dict,
        author_id: int,
        description: str | None = None,
        docs_button: bool = False,
        docs_key: str | None = None,
    ):
        super().__init__()
        self.msg = messages
        self.bot = bot
        self.help_data = help_data
        self.author_id = author_id
        self.docs_button = docs_button
        self.docs_key = docs_key

        self.description = description or self.msg['help_desc'].format(len(bot.guilds))

        container = discord.ui.Container(accent_colour=discord.Color(ACCENT_COLOR))
        add_text(container, self.description, maxsplit=1 if docs_button else 0)  # a command page: only its title apart

        if self.docs_button:
            docs_button_body = discord.ui.Button(
                label="See details of the command in the documentation",
                style=discord.ButtonStyle.link,
                emoji="<a:docs:1585626331281105008>",
                url=f"{DOCS_BASE_URL}/commands/{self.docs_key}",
            )
            container.add_item(discord.ui.ActionRow(docs_button_body))

        gallery = discord.ui.MediaGallery()
        gallery.add_item(media=BANNER_URL)
        container.add_item(gallery)

        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))
        container.add_item(HelpSelect(help_data, messages))
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.small))

        support_button = discord.ui.Button(
            label="Join support server",
            style=discord.ButtonStyle.url,
            emoji="<a:support:1585626376944226476>",
            url=SUPPORT_SERVER_URL,
        )
        privacy_button = discord.ui.Button(
            label="Privacy Policy",
            style=discord.ButtonStyle.url,
            emoji="<a:docs:1585626331281105008>",
            url=f"{DOCS_BASE_URL}/main/privacy-policy",
        )
        terms_button = discord.ui.Button(
            label="Terms of Service",
            style=discord.ButtonStyle.url,
            emoji="<a:docs:1585626331281105008>",
            url=f"{DOCS_BASE_URL}/main/terms-of-service",
        )

        container.add_item(discord.ui.ActionRow(make_invite_button(), support_button))
        container.add_item(discord.ui.ActionRow(privacy_button, terms_button))

        self.add_item(container)

    async def on_select(self, interaction: discord.Interaction, selected_key: str):
        try:
            data = self.help_data[selected_key]
            desc_display = (
                f"## Details for /{data['name']} command:\n\n"
                f"{data['desc']}\n\n"
                f"**{self.msg['com_syntax']}**\n {data['usage']}\n\n"
                f"**{self.msg['com_example']}**\n {data['example']}\n\n"
            )
            docs_key = data['docs']
        except Exception as e:
            description = self.msg['exception']
            view = GlobalLayout(messages=self.msg, description=description, docs_page="commands/help")
            logger.critical("%s[%s] raise critical exception - %r", interaction.user.name, interaction.user.id, e)
            await self._edit(interaction, view)
            return

        new_view = HelpView(
            messages=self.msg, bot=self.bot, help_data=self.help_data,
            author_id=self.author_id, description=desc_display,
            docs_button=True, docs_key=docs_key,
        )
        await self._edit(interaction, new_view)

    @staticmethod
    async def _edit(interaction: discord.Interaction, view: discord.ui.LayoutView) -> None:
        try:
            await interaction.response.edit_message(view=view)
        except (discord.NotFound, discord.InteractionResponded) as e:
            logger.warning("%s[%s] could not update help view: %s", interaction.user.name, interaction.user.id, e)
