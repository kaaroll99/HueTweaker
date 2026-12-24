import discord

from constants import ACCENT_COLOR

# The picture of the hourglass emoji. WebP: Discord doesn't convert an animated WebP cleanly to GIF.
HOURGLASS = discord.PartialEmoji.from_str("<a:history:1585626347995402340>")
HOURGLASS_URL = f"https://cdn.discordapp.com/emojis/{HOURGLASS.id}.webp?size=128&animated=true"


class CooldownLayout(discord.ui.LayoutView):
    def __init__(
        self,
        messages: dict,
        description: str = "",
        docs_page: str = "",
    ):
        super().__init__()

        container = discord.ui.Container(accent_colour=discord.Color(ACCENT_COLOR))

        thumbnail_block = discord.ui.Section(
            discord.ui.TextDisplay(description),
            accessory=discord.ui.Thumbnail(media=HOURGLASS_URL),
        )
        container.add_item(thumbnail_block)

        self.add_item(container)
