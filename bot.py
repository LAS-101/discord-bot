import random
from datetime import datetime, timedelta, timezone
from io import BytesIO
import hashlib
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import discord
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont  # pyright: ignore[reportMissingImports]

from config import PREFIX, TOKEN

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_candidates = [
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]

    for font_name in font_candidates:
        try:
            return ImageFont.truetype(font_name, size=size)
        except OSError:
            continue

    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        if not paragraph:
            lines.append("")
            continue

        words = paragraph.split()
        if not words:
            lines.append("")
            continue

        current_line = words[0]
        for word in words[1:]:
            candidate = f"{current_line} {word}"
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                current_line = candidate
            else:
                lines.append(current_line)
                current_line = word

        lines.append(current_line)

    return lines


def _content_source(message: discord.Message) -> str:
    if message.clean_content.strip():
        return message.clean_content.strip()
    if message.attachments:
        return "[attachment]"
    if message.embeds:
        return "[embed]"
    return "[no text content]"


def _author_badge_color(author_id: int) -> tuple[int, int, int]:
    digest = hashlib.sha1(str(author_id).encode("utf-8")).digest()
    return digest[0] // 2 + 64, digest[1] // 2 + 64, digest[2] // 2 + 64


def _is_image_attachment(attachment: discord.Attachment) -> bool:
    content_type = attachment.content_type or ""
    if content_type.startswith("image/"):
        return True

    suffix = Path(urlparse(attachment.url).path).suffix.lower()
    return suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


async def _read_attachment_image(attachment: discord.Attachment) -> Image.Image | None:
    if not _is_image_attachment(attachment):
        return None

    try:
        attachment_bytes = await attachment.read()
        return Image.open(BytesIO(attachment_bytes)).convert("RGBA")
    except Exception:
        return None


async def _read_avatar_image(member: discord.abc.User) -> Image.Image | None:
    try:
        avatar_bytes = await member.display_avatar.with_size(128).read()
        return Image.open(BytesIO(avatar_bytes)).convert("RGBA")
    except Exception:
        return None


def _cover_resize(image: Image.Image, target_width: int, target_height: int) -> Image.Image:
    source_width, source_height = image.size
    if source_width <= 0 or source_height <= 0:
        return image.copy()

    scale = max(target_width / source_width, target_height / source_height)
    resized_width = max(1, int(source_width * scale))
    resized_height = max(1, int(source_height * scale))
    resized_image = image.resize((resized_width, resized_height), Image.Resampling.LANCZOS)

    left = max(0, (resized_width - target_width) // 2)
    top = max(0, (resized_height - target_height) // 2)
    return resized_image.crop((left, top, left + target_width, top + target_height))


def _iter_visible_messages(messages: Iterable[discord.Message]) -> list[discord.Message]:
    visible_messages: list[discord.Message] = []
    for message in messages:
        if message.author.bot:
            continue

        if not message.clean_content.strip() and not message.attachments and not message.embeds:
            continue

        visible_messages.append(message)

    return visible_messages


async def _pick_random_message(channel: discord.TextChannel) -> discord.Message | None:
    channel_created_at = channel.created_at
    now = datetime.now(timezone.utc)
    if now <= channel_created_at:
        return None

    random_offset_seconds = random.randrange(int((now - channel_created_at).total_seconds()))
    target_time = channel_created_at + timedelta(seconds=random_offset_seconds)

    async for message in channel.history(after=target_time, limit=25, oldest_first=True):
        if message.author.bot:
            continue

        if not message.clean_content.strip() and not message.attachments and not message.embeds:
            continue

        return message

    async for message in channel.history(limit=100, oldest_first=False):
        if message.author.bot:
            continue

        if not message.clean_content.strip() and not message.attachments and not message.embeds:
            continue

        return message

    return None


async def _collect_message_slice(channel: discord.TextChannel, anchor_message: discord.Message) -> list[discord.Message]:
    surrounding_messages: list[discord.Message] = []

    async for message in channel.history(around=anchor_message, limit=8, oldest_first=True):
        surrounding_messages.append(message)

    visible_messages = _iter_visible_messages(surrounding_messages)
    if visible_messages:
        return visible_messages

    async for message in channel.history(limit=8, oldest_first=False):
        surrounding_messages.append(message)

    return _iter_visible_messages(reversed(surrounding_messages))


async def _render_chat_screenshot(channel: discord.TextChannel, messages: list[discord.Message]) -> BytesIO:
    width = 1280
    margin = 32
    top_bar_height = 78
    left_gutter = 88
    right_padding = 40
    content_width = width - left_gutter - right_padding

    header_font = _load_font(42, bold=True)
    author_font = _load_font(38, bold=True)
    meta_font = _load_font(26)
    body_font = _load_font(36)

    dummy_image = Image.new("RGBA", (width, 200), "#0f1116")
    dummy_draw = ImageDraw.Draw(dummy_image)
    line_gap = 14

    estimated_height = top_bar_height + margin
    message_layouts: list[dict[str, object]] = []

    for message in messages:
        text_lines = _wrap_text(dummy_draw, _content_source(message), body_font, content_width - left_gutter)
        if not text_lines:
            text_lines = [""]

        image_blocks: list[Image.Image] = []
        for attachment in message.attachments:
            image_block = await _read_attachment_image(attachment)
            if image_block is not None:
                image_blocks.append(image_block)

        message_layouts.append({
            "message": message,
            "text_lines": text_lines,
            "image_blocks": image_blocks,
        })

        estimated_height += 24
        estimated_height += 42
        estimated_height += len(text_lines) * 46
        for image_block in image_blocks:
            landscape_height = max(220, min(360, int((content_width - 24) / 1.58)))
            estimated_height += landscape_height + 14

    estimated_height += margin

    image = Image.new("RGBA", (width, max(480, estimated_height)), "#313338")
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, width, top_bar_height), fill="#2b2d31")
    draw.text((margin, 18), f"#{channel.name}", font=header_font, fill="#f2f3f5")
    draw.text((margin, 46), f"random old conversation from {channel.guild.name}", font=meta_font, fill="#b5bac1")

    y = top_bar_height + 22
    last_content_bottom = y
    for index, layout in enumerate(message_layouts):
        message = layout["message"]  # type: ignore[assignment]
        text_lines = layout["text_lines"]  # type: ignore[assignment]
        image_blocks = layout["image_blocks"]  # type: ignore[assignment]

        author = message.author
        badge_color = _author_badge_color(author.id)
        avatar_left = margin
        avatar_top = y + 8
        avatar_size = 44
        avatar_image = await _read_avatar_image(author)
        if avatar_image is not None:
            avatar_image = avatar_image.resize((avatar_size, avatar_size))
            mask = Image.new("L", (avatar_size, avatar_size), 0)
            mask_draw = ImageDraw.Draw(mask)
            mask_draw.ellipse((0, 0, avatar_size, avatar_size), fill=255)
            image.paste(avatar_image, (avatar_left, avatar_top), mask)
        else:
            draw.ellipse((avatar_left, avatar_top, avatar_left + avatar_size, avatar_top + avatar_size), fill=badge_color)

        initials = (author.display_name[:1] or "?").upper()
        initials_bbox = draw.textbbox((0, 0), initials, font=meta_font)
        initials_width = initials_bbox[2] - initials_bbox[0]
        initials_height = initials_bbox[3] - initials_bbox[1]
        if avatar_image is None:
            draw.text(
                (
                    avatar_left + (avatar_size - initials_width) / 2,
                    avatar_top + (avatar_size - initials_height) / 2 - 1,
                ),
                initials,
                font=meta_font,
                fill="#111318",
            )

        author_x = left_gutter
        author_y = y
        draw.text((author_x, author_y), author.display_name, font=author_font, fill="#f2f3f5")
        author_bbox = draw.textbbox((author_x, author_y), author.display_name, font=author_font)
        time_text = message.created_at.astimezone(timezone.utc).strftime("%H:%M")
        draw.text((author_bbox[2] + 12, author_y + 4), time_text, font=meta_font, fill="#949ba4")

        text_y = y + 30
        for text in text_lines:
            draw.text((author_x, text_y), text, font=body_font, fill="#dbdee1")
            bbox = draw.textbbox((author_x, text_y), text or " ", font=body_font)
            text_y += (bbox[3] - bbox[1]) + line_gap

        for attachment_image in image_blocks:
            if attachment_image.width <= 0 or attachment_image.height <= 0:
                continue

            max_image_width = width - left_gutter - right_padding
            landscape_width = max(460, min(max_image_width, 780))
            landscape_height = max(220, min(360, int(landscape_width / 1.58)))

            resized_image = _cover_resize(attachment_image, landscape_width, landscape_height)
            frame_x = author_x
            frame_y = text_y + 6
            frame = Image.new("RGBA", (landscape_width + 12, landscape_height + 12), (0, 0, 0, 0))
            frame_draw = ImageDraw.Draw(frame)
            frame_draw.rounded_rectangle((0, 0, landscape_width + 11, landscape_height + 11), radius=14, fill="#202225", outline="#3a3d44")
            frame.paste(resized_image, (6, 6))
            image.paste(frame, (frame_x - 6, frame_y), frame)
            text_y = frame_y + landscape_height + 12

        y = text_y + 8
        last_content_bottom = max(last_content_bottom, y)
        if index < len(message_layouts) - 1:
            y += 8
            last_content_bottom = max(last_content_bottom, y)

    cropped_height = min(image.height, max(480, last_content_bottom + margin))
    image = image.crop((0, 0, width, cropped_height))

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    print("Bot is ready!")


@bot.command(name="who")
async def who(ctx):
    """Responds with a fixed message when someone types !miboun."""
    await ctx.send("mahdy howa il mibouuuuuuun congrats u deserve it @MHDYISDEAD ")


@bot.command(name="randomshot")
@commands.guild_only()
async def randomshot(ctx):
    """Renders a random readable message from a channel as a screenshot-style image."""
    channel = ctx.channel
    if not isinstance(channel, discord.TextChannel):
        await ctx.send("This command only works in a text channel.")
        return

    permissions = channel.permissions_for(ctx.guild.me)
    if not permissions.send_messages:
        return
    if not permissions.attach_files:
        await ctx.send("I need the Attach Files permission in this channel to send the screenshot.")
        return

    status_message = await ctx.send(f"Scanning {channel.mention} for a random old message...")

    try:
        anchor_message = await _pick_random_message(channel)
        if anchor_message is None:
            await status_message.edit(content=f"I couldn't find any readable messages in {channel.mention}.")
            return

        message_slice = await _collect_message_slice(channel, anchor_message)
        if not message_slice:
            await status_message.edit(content=f"I couldn't build a conversation slice for {channel.mention}.")
            return

        screenshot = await _render_chat_screenshot(channel, message_slice)
        await status_message.delete()
        await ctx.send(
            f"Random conversation from {channel.mention}:",
            file=discord.File(fp=screenshot, filename="random-message.png"),
        )
    except Exception as error:
        await status_message.edit(content=f"Randomshot failed: {error}")


bot.run(TOKEN)
