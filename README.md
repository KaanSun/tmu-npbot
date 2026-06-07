# Discord Bot

A minimal Discord bot built with `discord.py` and slash commands.

## Environment

This project is meant to run inside a local `.venv` in the workspace root.
That keeps the bot's dependencies isolated from the system Python you are using right now.

## Setup

1. Create and activate a virtual environment.
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -e .
   ```
3. Copy `.env.example` to `.env` and set `DISCORD_TOKEN`.
   If you want slash commands to appear immediately in one test server, also set `DEV_GUILD_ID` to that server's ID.
4. Run the bot:
   ```bash
   discord-bot
   ```

## Make Targets

- `make venv` creates `.venv`
- `make install` creates `.venv` and installs the project in editable mode
- `make run` starts the bot from the virtual environment
- `make check` runs a quick syntax check

## Commands

- `/ping` replies with the current latency.
- `/npm query:<song>` searches MusicBrainz for a song, shows 5 matches privately, and posts the selected match publicly with cover art when available.

## MusicBrainz Notes

- The bot uses the MusicBrainz Web Service for search.
- It uses the Cover Art Archive for album art thumbnails.
- Set `DEV_GUILD_ID` in `.env` while testing so slash commands sync immediately to one server.
- MusicBrainz requests use a custom `User-Agent` and the bot keeps a small in-memory cache to reduce repeated lookups.

## Why `/` May Not Show Up Right Away

- Global slash commands can take time to propagate.
- The bot invite must include the `applications.commands` scope.
- For instant testing, set `DEV_GUILD_ID` in `.env` and restart the bot.
