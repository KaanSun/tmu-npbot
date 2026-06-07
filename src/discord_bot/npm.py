from __future__ import annotations

import logging

import discord
from discord import app_commands
from discord.ext import commands

from .musicbrainz import MusicBrainzClient, NpmMatch

logger = logging.getLogger(__name__)


def register_npm_command(bot: commands.Bot) -> None:
    @bot.tree.command(name="npm", description="Search MusicBrainz and post the selected song.")
    @app_commands.describe(query="Song title to search for")
    async def npm(interaction: discord.Interaction, query: str) -> None:
        musicbrainz = _get_musicbrainz_client(interaction)
        await interaction.response.defer(ephemeral=True, thinking=True)

        try:
            matches = await musicbrainz.search_recordings(query, limit=5)
        except Exception:
            logger.exception("MusicBrainz search failed for query %r", query)
            await interaction.followup.send(
                "I could not reach MusicBrainz right now. Try again in a moment.",
                ephemeral=True,
            )
            return

        if not matches:
            await interaction.followup.send(
                f'I could not find any matches for "{query}".',
                ephemeral=True,
            )
            return

        view = NpmResultsView(matches, requester_id=interaction.user.id)
        embeds = [build_result_embed(index + 1, match) for index, match in enumerate(matches)]
        await interaction.followup.send(
            content=f'Which song are you looking for? Results for "{query}":',
            embeds=embeds,
            view=view,
            ephemeral=True,
        )


def _get_musicbrainz_client(interaction: discord.Interaction) -> MusicBrainzClient:
    musicbrainz = getattr(interaction.client, "musicbrainz", None)
    if musicbrainz is None:
        raise RuntimeError("MusicBrainz client has not been initialised yet")
    return musicbrainz


def build_result_embed(number: int, match: NpmMatch) -> discord.Embed:
    release_text = match.release_title or "Unknown release"
    embed = discord.Embed(
        title=f"{number}. {match.recording_title}",
        url=match.recording_url,
        description=f"{match.artist_credit}\n{release_text}",
        color=discord.Color.blurple(),
    )
    if match.cover_art_url:
        embed.set_thumbnail(url=match.cover_art_url)
    embed.set_footer(text=f"MusicBrainz score: {match.score}")
    return embed


def build_public_embed(match: NpmMatch, requester_name: str) -> discord.Embed:
    release_text = match.release_title or "Unknown release"
    embed = discord.Embed(
        title=match.recording_title,
        url=match.recording_url,
        description=f"{match.artist_credit}\n{release_text}",
        color=discord.Color.green(),
    )
    if match.cover_art_url:
        embed.set_thumbnail(url=match.cover_art_url)
    embed.set_footer(text=f"Requested by {requester_name}")
    return embed


def build_public_content(match: NpmMatch, requester_name: str) -> str:
    release_text = match.release_title or "Unknown release"
    return (
        f"[{requester_name}'s current song:]\n"
        f"[{match.recording_title}]({match.recording_url})\n"
        f"{match.artist_credit} | {release_text}"
    )


class NpmResultsView(discord.ui.View):
    def __init__(self, matches: list[NpmMatch], requester_id: int) -> None:
        super().__init__(timeout=180)
        self._matches = matches
        self._requester_id = requester_id
        self._handled = False

        for index, match in enumerate(matches, start=1):
            self.add_item(NpmResultButton(index=index, match=match))

    async def publish_selection(
        self,
        interaction: discord.Interaction,
        match: NpmMatch,
    ) -> None:
        if self._handled:
            return

        self._handled = True
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True

        await interaction.edit_original_response(view=self)

        requester_name = interaction.user.display_name
        await interaction.followup.send(
            content=build_public_content(match, requester_name),
            embed=build_public_embed(match, requester_name),
        )


class NpmResultButton(discord.ui.Button):
    def __init__(self, index: int, match: NpmMatch) -> None:
        super().__init__(label=str(index), style=discord.ButtonStyle.primary)
        self._match = match

    async def callback(self, interaction: discord.Interaction) -> None:
        view = self.view
        if not isinstance(view, NpmResultsView):
            return

        if interaction.user.id != view._requester_id:
            await interaction.response.send_message(
                "Only the person who ran `/npm` can pick a result.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        await view.publish_selection(interaction, self._match)