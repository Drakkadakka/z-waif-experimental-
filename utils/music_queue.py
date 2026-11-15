"""Dependency-free music queue primitives.

Kept separate from :mod:`utils.discord_music` so the queue logic can be unit
tested without importing ``discord``/``yt_dlp``. The Discord music player is a
thin async wrapper around these classes.
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import List, Optional

#: Common audio/container extensions we treat as local files.
_AUDIO_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".opus", ".webm", ".mp4", ".mkv",
}

_YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "music.youtube.com")


def classify_source(query: str) -> str:
    """Classify a user supplied query.

    Returns one of ``"youtube"``, ``"url"``, ``"file"`` or ``"search"``. Empty
    input returns ``"search"``.
    """

    if not query:
        return "search"
    text = query.strip()
    lowered = text.lower()

    if any(host in lowered for host in _YOUTUBE_HOSTS):
        return "youtube"
    if lowered.startswith(("http://", "https://")):
        return "url"
    if os.path.exists(text) or os.path.splitext(lowered)[1] in _AUDIO_EXTENSIONS:
        return "file"
    return "search"


def to_yt_dlp_target(query: str, kind: Optional[str] = None) -> str:
    """Turn a query into the value handed to yt-dlp.

    Non-URL queries become a ``ytsearch`` request; URLs are passed through.
    """

    kind = kind or classify_source(query)
    if kind == "search":
        return "ytsearch1:{0}".format(query.strip())
    return query.strip()


def format_duration(seconds: Optional[float]) -> str:
    """Format a duration in seconds as ``H:MM:SS`` or ``M:SS``."""

    if not seconds or seconds < 0:
        return "live"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return "{0}:{1:02d}:{2:02d}".format(hours, minutes, secs)
    return "{0}:{1:02d}".format(minutes, secs)


@dataclass
class Track:
    """A single queued item."""

    url: str
    title: str = "Unknown title"
    duration: Optional[int] = None
    requester: Optional[str] = None
    kind: str = "url"

    def display(self) -> str:
        suffix = " (requested by {0})".format(self.requester) if self.requester else ""
        return "**{0}** [{1}]{2}".format(self.title, format_duration(self.duration), suffix)


class QueueFull(Exception):
    """Raised when a queue has reached its maximum size."""


class TrackQueue:
    """A small, thread-safe FIFO queue of :class:`Track` objects."""

    def __init__(self, max_size: int = 100) -> None:
        self._items: List[Track] = []
        self._max_size = max(1, int(max_size))
        self._lock = threading.RLock()
        self.now_playing: Optional[Track] = None
        self.loop: bool = False

    @property
    def max_size(self) -> int:
        return self._max_size

    def __len__(self) -> int:
        with self._lock:
            return len(self._items)

    def is_empty(self) -> bool:
        with self._lock:
            return not self._items

    def add(self, track: Track, front: bool = False) -> Track:
        """Add a track. Raises :class:`QueueFull` when at capacity."""

        with self._lock:
            if len(self._items) >= self._max_size:
                raise QueueFull("queue is full ({0} items)".format(self._max_size))
            if front:
                self._items.insert(0, track)
            else:
                self._items.append(track)
            return track

    def pop_next(self) -> Optional[Track]:
        with self._lock:
            if not self._items:
                return None
            return self._items.pop(0)

    def peek(self) -> Optional[Track]:
        with self._lock:
            return self._items[0] if self._items else None

    def remove_at(self, index: int) -> Optional[Track]:
        with self._lock:
            if 0 <= index < len(self._items):
                return self._items.pop(index)
            return None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def items(self) -> List[Track]:
        with self._lock:
            return list(self._items)
