# Discord Randomshot Bot

A small Discord bot that digs up a random old conversation from a channel and posts it as a Discord-style screenshot image.

## Command

| Command       | Description |
|---------------|-------------|
| `!randomshot` | Picks a random point in the current channel's history, grabs the surrounding messages, and renders them as a PNG "screenshot" (avatars, names, timestamps, text and image attachments). |

Notes:
- Works only in server text channels (not DMs).
- Messages from bots and empty messages are skipped.
- The bot needs the **Read Message History**, **Send Messages** and **Attach Files** permissions in the channel.

## Setup

1. **Requirements:** Python 3.10+.

2. **Install dependencies:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Create a bot** in the [Discord Developer Portal](https://discord.com/developers/applications):
   - Under **Bot**, copy the token.
   - Enable the **Message Content Intent**.
   - Invite the bot to your server with the `bot` scope and the permissions listed above.

4. **Configure the token** in a `.env` file at the project root:
   ```env
   DISCORD_TOKEN=your-bot-token-here
   ```

5. **Run the bot:**
   ```bash
   python bot.py
   ```

## Configuration

- The command prefix is set in [config.py](config.py) (`PREFIX = "!"`).
- Screenshots use the DejaVu Sans font if it is installed, and fall back to Pillow's default font otherwise.

## Project structure

```
bot.py            # Bot setup, the !randomshot command and the screenshot renderer
config.py         # Loads DISCORD_TOKEN from .env and sets the command prefix
requirements.txt  # discord.py, python-dotenv, Pillow
```
