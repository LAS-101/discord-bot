import os

from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = "!"

if not TOKEN:
    raise RuntimeError("Add DISCORD_TOKEN to your .env file before starting the bot.")
