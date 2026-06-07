from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any

import aiohttp

MUSICBRAINZ_API_BASE = "https://musicbrainz.org/ws/2"
COVER_ART_ARCHIVE_BASE = "https://coverartarchive.org"


@dataclass(frozen=True, slots=True)
class NpmMatch:
    recording_id: str
    recording_title: str
    artist_credit: str
    release_id: str | None
    release_title: str | None
    score: int
    recording_url: str
    release_url: str | None
    cover_art_url: str | None


class MusicBrainzClient:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._search_cache: dict[str, tuple[float, list[NpmMatch]]] = {}
        self._cover_cache: dict[str, tuple[float, str | None]] = {}
        self._search_lock = asyncio.Lock()
        self._search_ttl_seconds = 300.0
        self._cover_ttl_seconds = 24 * 60 * 60.0

    async def search_recordings(self, query: str, limit: int = 5) -> list[NpmMatch]:
        normalized_query = query.strip()
        if not normalized_query:
            return []

        cache_key = normalized_query.casefold()
        cached = self._search_cache.get(cache_key)
        now = time.monotonic()
        if cached and cached[0] > now:
            return list(cached[1][:limit])

        async with self._search_lock:
            cached = self._search_cache.get(cache_key)
            now = time.monotonic()
            if cached and cached[0] > now:
                return list(cached[1][:limit])

            search_query = normalized_query.replace('"', "")
            params = {
                "query": f'recording:"{search_query}"',
                "fmt": "json",
                "limit": str(limit),
            }
            async with self._session.get(f"{MUSICBRAINZ_API_BASE}/recording", params=params) as response:
                response.raise_for_status()
                payload: dict[str, Any] = await response.json()

        recordings = payload.get("recordings") or []
        matches: list[NpmMatch] = []
        for recording in recordings[:limit]:
            matches.append(await self._build_match(recording))

        self._search_cache[cache_key] = (time.monotonic() + self._search_ttl_seconds, matches)
        return list(matches)

    async def _build_match(self, recording: dict[str, Any]) -> NpmMatch:
        recording_id = str(recording.get("id", ""))
        recording_title = str(recording.get("title") or "Unknown title")
        artist_credit = self._format_artist_credit(recording.get("artist-credit") or [])
        score = int(recording.get("score") or 0)

        release_id = None
        release_title = None
        releases = recording.get("releases") or []
        if releases:
            release = releases[0]
            release_id = str(release.get("id") or "") or None
            release_title = str(release.get("title") or "") or None

        recording_url = f"https://musicbrainz.org/recording/{recording_id}"
        release_url = f"https://musicbrainz.org/release/{release_id}" if release_id else None
        cover_art_url = await self.get_cover_art_thumbnail(release_id) if release_id else None

        return NpmMatch(
            recording_id=recording_id,
            recording_title=recording_title,
            artist_credit=artist_credit,
            release_id=release_id,
            release_title=release_title,
            score=score,
            recording_url=recording_url,
            release_url=release_url,
            cover_art_url=cover_art_url,
        )

    async def get_cover_art_thumbnail(self, release_id: str) -> str | None:
        cache_key = release_id.casefold()
        cached = self._cover_cache.get(cache_key)
        now = time.monotonic()
        if cached and cached[0] > now:
            return cached[1]

        try:
            async with self._session.get(
                f"{COVER_ART_ARCHIVE_BASE}/release/{release_id}",
                headers={"Accept": "application/json"},
            ) as response:
                if response.status == 404:
                    self._cover_cache[cache_key] = (time.monotonic() + self._cover_ttl_seconds, None)
                    return None
                response.raise_for_status()
                payload: dict[str, Any] = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None

        thumbnail_url = self._extract_thumbnail_url(payload)
        self._cover_cache[cache_key] = (time.monotonic() + self._cover_ttl_seconds, thumbnail_url)
        return thumbnail_url

    @staticmethod
    def _extract_thumbnail_url(payload: dict[str, Any]) -> str | None:
        images = payload.get("images") or []
        if not images:
            return None

        front_image = next((image for image in images if image.get("front")), None)
        chosen_image = front_image or images[0]
        thumbnails = chosen_image.get("thumbnails") or {}
        return thumbnails.get("250") or thumbnails.get("small") or chosen_image.get("image")

    @staticmethod
    def _format_artist_credit(artist_credit: list[dict[str, Any]]) -> str:
        parts: list[str] = []
        for credit in artist_credit:
            parts.append(str(credit.get("name") or credit.get("artist", {}).get("name") or ""))
            parts.append(str(credit.get("joinphrase") or ""))

        artist_text = "".join(parts).strip()
        return artist_text or "Unknown artist"