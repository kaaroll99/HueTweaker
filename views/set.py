import logging
import time
from typing import Optional

import discord

from analytics.recorder import recorder
from constants import SHARE_CHANNEL_COOLDOWN, SHARE_USER_COOLDOWN
from core.database import model
from utils.color_format import ColorUtils, Colors, adjust_lightness, format_colors_label, gradient_suggestions
from utils.favorites_manager import add_favorite
from utils.history_manager import update_history
from utils.role_manager import (TOPROLE_MODE_AUTO, ApplyResult, ColorChangedSince, apply_color_role,
                                colored_roles_above, get_toprole_mode, revert_color_role, role_colors)
from utils.vote_manager import UsageQuota
from views.cooldown import CooldownLayout
from views.global_view import GlobalLayout, error_description, gradient_gate, make_invite_button, safe_defer
from views.match import MatchView

logger = logging.getLogger(__name__)

# One share per user and one per channel in each window.
share_user_quota = UsageQuota(1, SHARE_USER_COOLDOWN)
share_channel_quota = UsageQuota(1, SHARE_CHANNEL_COOLDOWN)


def can_write(interaction: discord.Interaction) -> bool:
    """Return True when the user may write in this channel, so a share never reaches a read-only one."""
    if isinstance(interaction.channel, discord.Thread):
        return interaction.permissions.send_messages_in_threads
    return interaction.permissions.send_messages


def hiding_role(member: discord.Member, role: discord.Role) -> discord.Role | None:
    """Return the member's highest colored role above ``role``, whose color shows instead, or None."""
    # The cached role is the fresh one: placing the block replaces the guild's roles in the cache.
    above = colored_roles_above(member.roles, member.guild.get_role(role.id) or role)
    return max(above) if above else None


async def hidden_warning(db, messages: dict, member: discord.Member, result: ApplyResult) -> str:
    """Return a warning when a higher colored role hides the changed color, else an empty string.

    The warning names the fix that works here: ``/setup toprole auto`` when the bot's role is
    above the hiding role, otherwise moving the bot's role.
    """
    hidden = hiding_role(member, result.role) if result.changed else None
    if hidden is None:
        return ""
    me = member.guild.me
    try:
        mode = get_toprole_mode(await db.select_one(model.Guilds, {"server": member.guild.id}))
    except Exception as e:
        logger.warning("Could not read the placement mode of guild %s: %r", member.guild.id, e)
        mode = None
    # auto places the block right below the bot's role, so it helps only when the bot is above the hiding role
    # (already in auto, running it again re-places a block that could not be moved before).
    if me is not None and hidden < me.top_role:
        fix = "color_hidden_fix_mode"
    else:
        fix = "color_hidden_fix_bot_role" if mode == TOPROLE_MODE_AUTO else "color_hidden_fix_both"
    return messages['color_hidden'].format(role=hidden.mention, fix=messages[fix].format(role=hidden.mention))


def share_view(messages: dict, user: discord.Member, colors: Colors, set_mention: str) -> tuple[discord.ui.LayoutView, discord.File]:
    """Return the public "Share in this channel" message and the image it shows."""
    image = ColorUtils.generate_preview_image(user.display_name, *colors)
    file = discord.File(fp=ColorUtils.to_bytes(image), filename="color_share.png")
    text = messages['share_text'].format(user=user.mention, color=format_colors_label(*colors), set=set_mention)
    view = discord.ui.LayoutView()
    view.add_item(discord.ui.Container(
        discord.ui.TextDisplay(text),
        discord.ui.MediaGallery(discord.MediaGalleryItem("attachment://" + file.filename)),
        accent_colour=discord.Color(colors[0]),
    ))
    return view, file


class Layout(discord.ui.LayoutView):
    """Result of a color change with an "Undo to previous color" button.

    ``prev_colors=None`` means the role did not exist before the change, so undo deletes it.
    ``set_colors`` are the colors this change set; undo refuses once the role has others.
    ``undo_lock=True`` disables the button (nothing changed).
    ``owner_buttons`` adds ⭐ Save to favorites, 📣 Share in this channel and, with ``gradients`` (the server has Server Boost)
    for a solid color, 🌈 Make it a gradient; off for ``/force set``, where the color isn't the author's.
    """

    def __init__(
        self,
        messages: dict,
        set_colors: Colors,
        prev_colors: Optional[Colors] = None,
        role_id: Optional[int] = None,
        author_id: Optional[int] = None,
        description: str = "",
        undo_lock: bool = False,
        owner_buttons: bool = False,
        gradients: bool = False,
    ):
        super().__init__()
        self.msg = messages
        self.color = discord.Color(set_colors[0])
        self.set_colors = set_colors
        self.prev_colors = prev_colors
        self.role_id = role_id
        self.author_id = author_id
        self.description = description
        self.undo_lock = undo_lock

        container = discord.ui.Container(accent_colour=self.color)
        self.text_display = discord.ui.TextDisplay(self.description)
        container.add_item(self.text_display)
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        self.revert_btn = discord.ui.Button(
            label=self.msg['revert_button'],
            style=discord.ButtonStyle.secondary,
            emoji="<a:back:1585626310850514974>",
            disabled=self.undo_lock,
        )
        self.revert_btn.callback = self._on_revert
        buttons = [self.revert_btn]

        self.gradient_entries = []
        if owner_buttons:
            favorite_btn = discord.ui.Button(label="Save to favorites", emoji="<a:fav:1585626337786339358>", style=discord.ButtonStyle.secondary)
            favorite_btn.callback = self._on_favorite
            buttons.append(favorite_btn)
            share_btn = discord.ui.Button(label="Share in this channel", emoji="<a:share:1585626370837446717>", style=discord.ButtonStyle.secondary)
            share_btn.callback = self._on_share
            buttons.append(share_btn)
            if gradients and set_colors[1] is None:
                self.gradient_entries = gradient_suggestions(set_colors[0])
            if self.gradient_entries:
                gradient_btn = discord.ui.Button(label="Make it a gradient", emoji="<a:gradient:1585626343809360027>", style=discord.ButtonStyle.primary)
                gradient_btn.callback = self._on_gradient
                buttons.append(gradient_btn)

        container.add_item(discord.ui.ActionRow(*buttons, make_invite_button()))

        self.add_item(container)

    @classmethod
    def from_result(
        cls,
        messages: dict,
        result: ApplyResult,
        author_id: int,
        description: str,
        owner_buttons: bool = True,
    ) -> "Layout":
        """Build the result view from an ``ApplyResult``; Undo is disabled when nothing changed."""
        return cls(
            messages=messages,
            set_colors=result.colors,
            prev_colors=result.prev_colors,
            role_id=result.role.id,
            author_id=author_id,
            description=description,
            undo_lock=not result.changed,
            owner_buttons=owner_buttons,
            gradients="ENHANCED_ROLE_COLORS" in result.role.guild.features,
        )

    def _set_description(self, description: str) -> None:
        self.description = description
        self.text_display.content = description

    async def _reject_other_user(self, interaction: discord.Interaction) -> bool:
        """Answer someone other than the author and return True; return False for the author."""
        if interaction.user.id == self.author_id:
            return False
        try:
            await interaction.response.send_message(self.msg["revert_not_author"], ephemeral=True)
        except discord.HTTPException:
            pass
        return True

    async def _on_favorite(self, interaction: discord.Interaction):
        if await self._reject_other_user(interaction) or not await safe_defer(interaction, ephemeral=True, thinking=True):
            return
        label = format_colors_label(*self.set_colors)
        try:
            key = await add_favorite(interaction.client.db, interaction.user.id, self.set_colors)
            view = GlobalLayout(self.msg, self.msg[key].format(label), "commands/favorites-add")
            await interaction.followup.send(view=view, ephemeral=True)
            logger.info("%s[%s] saved %s to favorites from the result: %s", interaction.user.name, interaction.locale, label, key)
        except Exception as e:
            logger.warning("%s[%s] failed to save favorite: %r", interaction.user.name, interaction.locale, e)
            try:
                await interaction.followup.send(error_description(self.msg, e), ephemeral=True)
            except discord.HTTPException:
                pass

    async def _on_share(self, interaction: discord.Interaction):
        """Post the author's current color publicly in this channel, without pings."""
        if await self._reject_other_user(interaction):
            return
        user = interaction.user
        try:
            role = interaction.guild.get_role(self.role_id)
            if role is None or not can_write(interaction):
                key = 'share_no_color' if role is None else 'share_no_permission'
                await interaction.response.send_message(view=GlobalLayout(self.msg, self.msg[key], "commands/set"),
                                                        ephemeral=True)
                return
            wait = max(share_user_quota.retry_after(user.id), share_channel_quota.retry_after(interaction.channel_id))
            if wait > 0:
                text = self.msg['share_cooldown'].format(int(time.time() + wait))
                await interaction.response.send_message(view=CooldownLayout(self.msg, text), ephemeral=True)
                return
            # Before sending, so a double click posts once.
            share_user_quota.consume(user.id)
            share_channel_quota.consume(interaction.channel_id)

            colors = role_colors(role)  # not set_colors: the color may have been undone or changed since
            label = format_colors_label(*colors)
            view, file = share_view(self.msg, user, colors, await interaction.client.get_cog("SetCog").mention("set"))
            await interaction.response.send_message(view=view, file=file, allowed_mentions=discord.AllowedMentions.none())
            recorder.share(interaction, colors)
            logger.info("%s[%s] shared color %s", user.name, interaction.locale, label)
        except Exception as e:
            logger.warning("%s[%s] failed to share color: %r", user.name, interaction.locale, e)
            try:
                await interaction.followup.send(error_description(self.msg, e), ephemeral=True)
            except discord.HTTPException:
                pass

    async def _on_gradient(self, interaction: discord.Interaction):
        """Show gradients that start with this color; setting one runs the /set flow (vote, preview)."""
        if await self._reject_other_user(interaction):
            return
        image = ColorUtils.generate_color_list_image(interaction.user.display_name, self.gradient_entries)
        file = discord.File(fp=ColorUtils.to_bytes(image), filename="gradient_suggestions.png")
        view = MatchView(self.msg, self.msg['gradient_suggest_title'], file, self.gradient_entries,
                         author_id=self.author_id, docs_page="commands/gradient",
                         on_set=interaction.client.get_cog("SetCog").set_flow("suggest"))
        await interaction.response.send_message(view=view, file=file, ephemeral=True)
        logger.info("%s[%s] opened gradient suggestions for %s", interaction.user.name, interaction.locale,
                    format_colors_label(*self.set_colors))

    async def _on_revert(self, interaction: discord.Interaction):
        if await self._reject_other_user(interaction):
            return

        if not await safe_defer(interaction):
            return

        guild = interaction.guild
        self.revert_btn.disabled = True

        try:
            if guild is None or self.role_id is None or guild.get_role(self.role_id) is None:
                self._set_description(self.msg['revert_not_found'])
                await interaction.edit_original_response(view=self)
                return

            try:
                await revert_color_role(guild, self.role_id, self.prev_colors, self.set_colors)
            except ColorChangedSince:
                self._set_description(self.msg['revert_changed'])
                await interaction.edit_original_response(view=self)
                return

            if self.prev_colors is None:
                self._set_description(self.msg['revert_removed'])
                label = "none"
            else:
                label = format_colors_label(*self.prev_colors)
                self._set_description(self.msg['color_reverted'].format(label))
            await interaction.edit_original_response(view=self)
            logger.info("%s[%s] reverted color of role %s to %s", interaction.user.name, interaction.locale, self.role_id, label)
        except Exception as e:
            logger.warning("%s[%s] failed to revert color: %r", interaction.user.name, interaction.locale, e)
            try:
                await interaction.followup.send(error_description(self.msg, e), ephemeral=True)
            except discord.HTTPException:
                pass


async def apply_from_button(
    view: discord.ui.LayoutView,
    interaction: discord.Interaction,
    colors: Colors,
    source: str,
    success_key: str,
    require_vote: bool = True,
) -> None:
    """Apply a color the user already has or an admin prepared (favorites, history, palette) right away.

    New colors go through ``BaseCog.set_flow`` instead, with a preview and the free limit.

    ``view`` provides ``msg``, ``bot``, ``author_id`` and ``docs_page``. A gradient goes through
    ``gradient_gate``; the result is sent as a ``Layout`` with Undo.
    """
    msg = view.msg
    if view.author_id is not None and interaction.user.id != view.author_id:
        await interaction.response.send_message(msg['revert_not_author'], ephemeral=True)
        return
    if not await safe_defer(interaction, ephemeral=True, thinking=True):
        return

    primary, secondary, tertiary = colors
    label = format_colors_label(*colors)
    db = view.bot.db
    try:
        if secondary is not None:
            blocked = await gradient_gate(msg, view.bot.votes, interaction, source, view.docs_page,
                                          require_vote=require_vote)
            if blocked is not None:
                await interaction.followup.send(view=blocked, ephemeral=True)
                return

        result = await apply_color_role(interaction.guild, interaction.user, primary, secondary, db,
                                        view.bot.user.id, tertiary_val=tertiary)
        if result.changed:
            description = msg[success_key].format(label)
            await update_history(db, interaction.user.id, interaction.guild.id, *colors)
            recorder.color(interaction, source, colors)
        else:
            description = msg['color_same']

        warning = await hidden_warning(db, msg, interaction.user, result)
        if warning:
            description = f"{description.rstrip()}\n{warning}"
        elif result.changed:
            description = await view.bot.get_cog("SetCog").add_tip(interaction, description, source, colors)
        await interaction.followup.send(view=Layout.from_result(msg, result, interaction.user.id, description),
                                        ephemeral=True)
        logger.info("%s[%s] applied %s color %s", interaction.user.name, interaction.locale, source, label)
    except Exception as e:
        logger.warning("%s[%s] failed to apply %s color: %r", interaction.user.name, interaction.locale, source, e)
        try:
            await interaction.followup.send(error_description(msg, e), ephemeral=True)
        except discord.HTTPException:
            pass


# One Lighter/Darker press moves the HLS lightness by 10%.
LIGHTNESS_STEP = 0.1


class ConfirmationView(discord.ui.LayoutView):
    """Accept/Cancel prompt; after ``wait()``, ``value`` is True, False, or None on timeout.

    With ``colors`` and ``render`` (colors -> preview ``discord.File``), a solid color or gradient also
    gets Lighter/Darker buttons that re-render the preview; ``colors`` then holds the final choice.
    """

    def __init__(self, author_id, text, color=discord.Color.default(), image_url=None,
                 colors: Optional[Colors] = None, render=None):
        super().__init__(timeout=60)
        self.author_id = author_id
        self.value = None
        self.colors = colors
        self.render = render

        container = self.container = discord.ui.Container(accent_colour=color)
        container.add_item(discord.ui.TextDisplay(text))
        container.add_item(discord.ui.Separator(spacing=discord.SeparatorSpacing.large))

        if image_url:
            gallery = discord.ui.MediaGallery()
            gallery.add_item(media=image_url)
            container.add_item(gallery)

        confirm_btn = discord.ui.Button(
            label="Accept",
            emoji="<a:check:1585626323924287489>",
            style=discord.ButtonStyle.green,
        )
        cancel_btn = discord.ui.Button(
            label="Cancel",
            emoji="<a:back:1585626310850514974>",
            style=discord.ButtonStyle.red,
        )
        confirm_btn.callback = self._on_confirm
        cancel_btn.callback = self._on_cancel

        buttons = [confirm_btn, cancel_btn]
        # Holographic is a fixed Discord preset, so only solid colors and gradients can be adjusted.
        if colors is not None and render is not None and colors[2] is None:
            for label, emoji, delta in (("Lighter", "<a:lighter:1585626357713342606>", LIGHTNESS_STEP), ("Darker", "<a:darker:1585626327484989532>", -LIGHTNESS_STEP)):
                button = discord.ui.Button(label=label, emoji=emoji, style=discord.ButtonStyle.secondary)
                button.callback = self._make_adjust(delta)
                buttons.append(button)
        container.add_item(discord.ui.ActionRow(*buttons, make_invite_button()))
        self.add_item(container)

    def _make_adjust(self, delta: float):
        async def _adjust(interaction: discord.Interaction):
            if interaction.user.id != self.author_id:
                await interaction.response.send_message("This is not your confirmation.", ephemeral=True)
                return
            primary, secondary, _ = self.colors
            self.colors = (adjust_lightness(primary, delta),
                           None if secondary is None else adjust_lightness(secondary, delta), None)
            self.container.accent_colour = discord.Color(self.colors[0])
            await interaction.response.edit_message(view=self, attachments=[self.render(self.colors)])
        return _adjust

    async def _on_confirm(self, interaction: discord.Interaction):
        await self._resolve(interaction, True)

    async def _on_cancel(self, interaction: discord.Interaction):
        await self._resolve(interaction, False)

    async def _resolve(self, interaction: discord.Interaction, value: bool):
        if interaction.user.id != self.author_id:
            try:
                await interaction.response.send_message("This is not your confirmation.", ephemeral=True)
            except discord.HTTPException:
                pass
            return

        if self.value is not None:
            return

        self.value = value
        self.stop()

        try:
            await interaction.response.defer()
        except (discord.NotFound, discord.InteractionResponded):
            pass
        except discord.HTTPException as e:
            logger.warning("%s[%s] failed to acknowledge confirmation: %s", interaction.user.name, interaction.user.id, e)

    async def on_error(self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item) -> None:
        logger.error("%s[%s] error in ConfirmationView: %r", interaction.user.name, interaction.user.id, error, exc_info=error)
