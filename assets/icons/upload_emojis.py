"""Upload the icons as Application Emojis of the bot whose token is in assets/token.yml (REST only, no gateway).

usage (from the repository root): python3 assets/icons/upload_emojis.py [--replace back,bubble] [assets/icons/png-filled]
Existing emoji names are skipped unless listed in --replace: those are uploaded under a temporary name first,
then the old emoji is deleted and the new one renamed, so a failed upload leaves the old one in place.
Replaced emojis get a new id: messages already sent with the old id show :name: as text.
Prints the <:name:id> strings to use in the code.
"""
import asyncio
import io
import pathlib
import sys

import discord
from PIL import Image

from constants import BOT_ID
from utils.data_loader import load_yml

SIZE = 550
MAX_BYTES = 256 * 1024  # Discord's emoji limit


async def main(src: pathlib.Path, replace: set[str]) -> None:
    client = discord.Client(intents=discord.Intents.none())
    await client.login(load_yml("assets/token.yml")["TOKEN"])
    try:
        app = await client.application_info()
        if app.id != BOT_ID:
            sys.exit(f"token belongs to {app.name} ({app.id}), not BOT_ID {BOT_ID}: nothing uploaded")
        existing = {e.name: e for e in await client.fetch_application_emojis()}
        for png in sorted(src.glob("*.png")):
            emoji = existing.get(png.stem)
            if emoji is None or png.stem in replace:
                buf = io.BytesIO()
                Image.open(png).resize((SIZE, SIZE), Image.NEAREST).save(buf, "PNG", optimize=True)
                if buf.tell() > MAX_BYTES:
                    print(f"skip {png.stem}: {buf.tell() // 1024} KB > 256 KB")
                    continue
                old = emoji
                emoji = await client.create_application_emoji(
                    name=png.stem if old is None else f"{png.stem}_new", image=buf.getvalue()
                )
                if old is not None:
                    await old.delete()
                    emoji = await emoji.edit(name=png.stem)
                print(f"{'added' if old is None else 'replaced'}  {emoji}  ({buf.tell() // 1024} KB)")
            else:
                print(f"exists  {emoji}")
    finally:
        await client.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    replace = set()
    if args[:1] == ["--replace"]:
        replace, args = set(args[1].split(",")), args[2:]
    asyncio.run(main(pathlib.Path(args[0] if args else "assets/icons/png-filled"), replace))
