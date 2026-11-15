"""Calendar Sync module.

Implements the README's "Calendar Sync" item. Reads iCalendar (``.ics``) feeds
from local files and/or remote URLs (which covers Google Calendar and Outlook
"secret address" / published ICS feeds without OAuth), parses them with the
standard library, and exposes upcoming events as a natural-language command and
a short summary for LLM prompts.

Genuinely dependency-free apart from the optional ``requests`` used to fetch
remote feeds.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore


def _parse_ics_datetime(value: str, params: Dict[str, str]) -> Optional[datetime]:
    """Parse an iCalendar date/time value into a naive local datetime."""

    if not value:
        return None
    value = value.strip()
    is_date_only = params.get("VALUE", "").upper() == "DATE" or "T" not in value

    try:
        if is_date_only:
            return datetime.strptime(value[:8], "%Y%m%d")
        if value.endswith("Z"):
            parsed = datetime.strptime(value[:15], "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
            return parsed.astimezone().replace(tzinfo=None)
        return datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    except (ValueError, TypeError):
        return None


def _unfold_ics(text: str) -> List[str]:
    """Un-fold RFC 5545 long lines (continuation lines start with space/tab)."""

    lines: List[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def _split_property(line: str):
    """Split ``NAME;PARAM=VAL:value`` into ``(name, params, value)``."""

    if ":" not in line:
        return None, {}, ""
    head, value = line.split(":", 1)
    parts = head.split(";")
    name = parts[0].upper()
    params: Dict[str, str] = {}
    for part in parts[1:]:
        if "=" in part:
            key, val = part.split("=", 1)
            params[key.upper()] = val
    return name, params, value


@dataclass
class CalendarEvent:
    summary: str
    start: datetime
    end: Optional[datetime] = None
    all_day: bool = False
    location: str = ""
    description: str = ""
    source: str = ""

    def when(self, now: Optional[datetime] = None) -> str:
        now = now or datetime.now()
        if self.all_day:
            if self.start.date() == now.date():
                return "today (all day)"
            if self.start.date() == (now + timedelta(days=1)).date():
                return "tomorrow (all day)"
            return self.start.strftime("%a %d %b (all day)")
        delta_days = (self.start.date() - now.date()).days
        time_str = self.start.strftime("%H:%M")
        if delta_days == 0:
            return "today at {0}".format(time_str)
        if delta_days == 1:
            return "tomorrow at {0}".format(time_str)
        return self.start.strftime("%a %d %b at {0}".format(time_str))

    def display(self, now: Optional[datetime] = None) -> str:
        text = "**{0}** - {1}".format(self.summary or "(untitled)", self.when(now))
        if self.location:
            text += " @ {0}".format(self.location)
        return text


class CalendarService:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("calendar_cache.json"))
        self._lock = threading.RLock()
        self.default_days = int(os.environ.get("CALENDAR_LOOKAHEAD_DAYS", "7"))
        self._cache_ttl = int(os.environ.get("CALENDAR_CACHE_TTL", "600"))
        self._events: List[CalendarEvent] = []
        self._loaded_at = 0.0
        self.sources = self._read_sources()

    @staticmethod
    def _read_sources() -> List[Dict[str, str]]:
        sources: List[Dict[str, str]] = []
        path = os.environ.get("CALENDAR_ICS_PATH", "").strip()
        if path:
            sources.append({"kind": "file", "value": path})
        url = os.environ.get("CALENDAR_ICS_URL", "").strip()
        if url:
            sources.append({"kind": "url", "value": url})
        return sources

    # -- loading -----------------------------------------------------------
    def _read_source(self, source: Dict[str, str]) -> Optional[str]:
        if source["kind"] == "file":
            try:
                with open(source["value"], "r", encoding="utf-8", errors="replace") as handle:
                    return handle.read()
            except OSError as exc:
                logging.debug("Could not read calendar file %s: %s", source["value"], exc)
                return None
        if source["kind"] == "url":
            if not requests:
                return None
            try:
                response = requests.get(source["value"], timeout=10)
                if response.status_code == 200:
                    self._store.mutate(lambda data: data.__setitem__(
                        "last_url_body", {"value": response.text, "fetched_at": time.time()}
                    ))
                    return response.text
            except Exception as exc:
                logging.debug("Could not fetch calendar URL: %s", exc)
            # Fall back to the last successful download.
            cached = self._store.data.get("last_url_body") if isinstance(self._store.data, dict) else None
            if cached:
                return cached.get("value")
        return None

    def load_events(self, force: bool = False) -> List[CalendarEvent]:
        with self._lock:
            if not force and self._events and (time.time() - self._loaded_at) < self._cache_ttl:
                return list(self._events)

            events: List[CalendarEvent] = []
            for source in self.sources:
                body = self._read_source(source)
                if body:
                    events.extend(parse_ics(body, source=source["value"]))
            events.sort(key=lambda event: event.start)
            self._events = events
            self._loaded_at = time.time()
            return list(events)

    def upcoming_events(self, days: Optional[int] = None, limit: int = 10) -> List[CalendarEvent]:
        days = self.default_days if days is None else days
        now = datetime.now()
        horizon = now + timedelta(days=days)
        upcoming = []
        for event in self.load_events():
            reference = event.end or event.start
            if reference < now:
                continue
            if event.start > horizon:
                continue
            upcoming.append(event)
        return upcoming[:limit]

    # -- integrations ------------------------------------------------------
    def summary(self) -> str:
        events = self.upcoming_events(days=1, limit=1)
        if not events:
            return "No upcoming events in the near future."
        return "Next calendar event: {0}".format(events[0].display())

    def handle_text_command(self, text: str) -> Optional[str]:
        if not text:
            return None
        lowered = text.lower().strip()
        triggers = ("calendar", "schedule", "next event", "upcoming event", "appointment", "meeting")
        if not any(trigger in lowered for trigger in triggers):
            return None

        if not self.sources:
            return "📅 No calendar is configured (set CALENDAR_ICS_PATH or CALENDAR_ICS_URL)."

        events = self.upcoming_events(days=self.default_days, limit=5)
        if not events:
            return "📅 Nothing on your calendar in the next {0} day(s).".format(self.default_days)

        lines = ["📅 Upcoming events:"]
        lines.extend("• {0}".format(event.display()) for event in events)
        return "\n".join(lines)

    def status(self) -> Dict[str, Any]:
        return {
            "sources": len(self.sources),
            "events_cached": len(self._events),
            "lookahead_days": self.default_days,
        }


def parse_ics(text: str, source: str = "") -> List[CalendarEvent]:
    """Parse an iCalendar document into a list of :class:`CalendarEvent`."""

    events: List[CalendarEvent] = []
    current: Optional[Dict[str, Any]] = None

    for line in _unfold_ics(text):
        stripped = line.strip()
        if stripped == "BEGIN:VEVENT":
            current = {}
            continue
        if stripped == "END:VEVENT":
            if current is not None:
                start = current.get("start")
                if start is not None:
                    events.append(CalendarEvent(
                        summary=current.get("summary", "(untitled)"),
                        start=start,
                        end=current.get("end"),
                        all_day=current.get("all_day", False),
                        location=current.get("location", ""),
                        description=current.get("description", ""),
                        source=source,
                    ))
            current = None
            continue
        if current is None:
            continue

        name, params, value = _split_property(line)
        if name == "DTSTART":
            current["start"] = _parse_ics_datetime(value, params)
            current["all_day"] = params.get("VALUE", "").upper() == "DATE" or "T" not in value
        elif name == "DTEND":
            current["end"] = _parse_ics_datetime(value, params)
        elif name == "SUMMARY":
            current["summary"] = value.replace("\\,", ",").replace("\\n", " ").strip()
        elif name == "LOCATION":
            current["location"] = value.replace("\\,", ",").strip()
        elif name == "DESCRIPTION":
            current["description"] = value.replace("\\n", " ").strip()

    return events


_service_singleton: Optional[CalendarService] = None
_lock = threading.Lock()


def get_calendar_service() -> CalendarService:
    global _service_singleton
    if _service_singleton is None:
        with _lock:
            if _service_singleton is None:
                _service_singleton = CalendarService()
    return _service_singleton
