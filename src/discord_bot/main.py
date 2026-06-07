from __future__ import annotations

import logging
import os

import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

from .musicbrainz import MusicBrainzClient
from .npm import register_npm_command

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DiscordBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)
        self.http_session: aiohttp.ClientSession | None = None
        self.musicbrainz: MusicBrainzClient | None = None

    async def setup_hook(self) -> None:
        self.http_session = aiohttp.ClientSession(
            headers={
                "User-Agent": "PeacefulEos/0.1 (discord bot; contact: set in repo)"
            }
        )
        self.musicbrainz = MusicBrainzClient(self.http_session)

        dev_guild = os.getenv("DEV_GUILD_ID")
        if dev_guild:
            guild = discord.Object(id=int(dev_guild))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info("Application commands copied and synced for dev guild %s", dev_guild)
        else:
            await self.tree.sync()
            logger.info("Application commands synced")

    async def close(self) -> None:
        if self.http_session is not None:
            await self.http_session.close()
            self.http_session = None

        await super().close()


bot = DiscordBot()
register_npm_command(bot)


@bot.event
async def on_ready() -> None:
    if bot.user is not None:
        logger.info("Logged in as %s (%s)", bot.user, bot.user.id)
    else:
        logger.info("Logged in, but bot user is unavailable")

# List of all commands below:
# -----------------------------------------------------------------------------------

@bot.tree.command(name="ping", description="Check whether the bot is alive.")
async def ping(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(f"Pong! `{round(bot.latency * 1000)}ms`")


    

# Commands end here 
# -----------------------------------------------------------------------------------



def main() -> None:
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN is not set")

    bot.run(token)


if __name__ == "__main__":
    main()
