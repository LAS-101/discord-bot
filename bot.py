import os

import discord
from discord.ext import commands

TOKEN = os.environ.get("DISCORD_TOKEN")
PREFIX = "!"

if not TOKEN:
    raise RuntimeError("Set the DISCORD_TOKEN environment variable before starting the bot.")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    print("Bot is ready!")


@bot.command(name="who")
async def who(ctx):
    """Responds with a fixed message when someone types !miboun."""
    await ctx.send("mahdy howa il mibouuuuuuun congrats u deserve it @MHDYISDEAD ")


bot.run(TOKEN)
