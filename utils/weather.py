"""Weather Integration module.

Implements the README's "Weather Integration" item. Uses the free Open-Meteo
API (no API key required) for geocoding and forecasts, caches results on disk
with a TTL, degrades gracefully when offline, and exposes a natural-language
command parser plus a one-line summary that can be injected into LLM prompts.

Nothing here depends on the rest of the app, so it is safe to import anywhere.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import requests  # type: ignore
except Exception:  # pragma: no cover
    requests = None  # type: ignore

_GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

#: WMO weather interpretation codes -> (description, emoji).
_WMO_CODES: Dict[int, tuple] = {
    0: ("clear sky", "☀️"),
    1: ("mainly clear", "🌤️"),
    2: ("partly cloudy", "⛅"),
    3: ("overcast", "☁️"),
    45: ("fog", "🌫️"),
    48: ("depositing rime fog", "🌫️"),
    51: ("light drizzle", "🌦️"),
    53: ("moderate drizzle", "🌦️"),
    55: ("dense drizzle", "🌦️"),
    56: ("light freezing drizzle", "🌧️"),
    57: ("dense freezing drizzle", "🌧️"),
    61: ("slight rain", "🌦️"),
    63: ("moderate rain", "🌧️"),
    65: ("heavy rain", "🌧️"),
    66: ("light freezing rain", "🌧️"),
    67: ("heavy freezing rain", "🌧️"),
    71: ("slight snow", "🌨️"),
    73: ("moderate snow", "🌨️"),
    75: ("heavy snow", "❄️"),
    77: ("snow grains", "🌨️"),
    80: ("slight rain showers", "🌦️"),
    81: ("moderate rain showers", "🌧️"),
    82: ("violent rain showers", "⛈️"),
    85: ("slight snow showers", "🌨️"),
    86: ("heavy snow showers", "❄️"),
    95: ("thunderstorm", "⛈️"),
    96: ("thunderstorm with slight hail", "⛈️"),
    99: ("thunderstorm with heavy hail", "⛈️"),
}


def describe_weather_code(code: Optional[int]) -> tuple:
    if code is None:
        return ("unknown", "❔")
    return _WMO_CODES.get(int(code), ("unknown", "❔"))


@dataclass
class WeatherResult:
    ok: bool
    location: str = ""
    temperature: Optional[float] = None
    apparent: Optional[float] = None
    humidity: Optional[float] = None
    wind: Optional[float] = None
    description: str = ""
    emoji: str = "❔"
    daily: List[Dict[str, Any]] = field(default_factory=list)
    fetched_at: float = 0.0
    detail: str = ""

    def one_line(self) -> str:
        if not self.ok:
            return "Weather unavailable ({0}).".format(self.detail or "unknown error")
        parts = ["{0} {1}".format(self.emoji, self.description)]
        if self.temperature is not None:
            parts.append("{0:.0f}°C".format(self.temperature))
        if self.apparent is not None and self.temperature is not None and abs((self.apparent or 0) - self.temperature) >= 2:
            parts.append("feels like {0:.0f}°C".format(self.apparent))
        if self.humidity is not None:
            parts.append("{0:.0f}% humidity".format(self.humidity))
        if self.wind is not None:
            parts.append("{0:.0f} km/h wind".format(self.wind))
        return "{0}: {1}".format(self.location or "here", ", ".join(parts))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "location": self.location,
            "temperature": self.temperature,
            "apparent": self.apparent,
            "humidity": self.humidity,
            "wind": self.wind,
            "description": self.description,
            "emoji": self.emoji,
            "daily": self.daily,
            "fetched_at": self.fetched_at,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WeatherResult":
        return cls(**{key: data.get(key) for key in (
            "ok", "location", "temperature", "apparent", "humidity", "wind",
            "description", "emoji", "daily", "fetched_at", "detail",
        ) if key in data})


class WeatherService:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("weather_cache.json"))
        self._lock = threading.RLock()
        self.default_location = os.environ.get("WEATHER_LOCATION", "").strip()
        self.ttl = int(os.environ.get("WEATHER_CACHE_TTL", "900"))

    # -- network -----------------------------------------------------------
    def _geocode(self, location: str) -> Optional[tuple]:
        if not requests or not location:
            return None
        try:
            response = requests.get(
                _GEOCODE_URL,
                params={"name": location, "count": 1, "language": "en", "format": "json"},
                timeout=8,
            )
            if response.status_code != 200:
                return None
            results = response.json().get("results") or []
            if not results:
                return None
            top = results[0]
            return float(top["latitude"]), float(top["longitude"]), top.get("name", location)
        except Exception as exc:
            logging.debug("Geocode failed for %s: %s", location, exc)
            return None

    def _fetch(self, location: str) -> WeatherResult:
        geo = self._geocode(location)
        if geo is None:
            return WeatherResult(False, location=location, detail="could not find that location")
        lat, lon, name = geo
        try:
            response = requests.get(
                _FORECAST_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min",
                    "timezone": "auto",
                    "forecast_days": 3,
                },
                timeout=8,
            )
            if response.status_code != 200:
                return WeatherResult(False, location=name, detail="HTTP {0}".format(response.status_code))
            payload = response.json()
        except Exception as exc:
            return WeatherResult(False, location=name, detail=str(exc))

        current = payload.get("current", {})
        description, emoji = describe_weather_code(current.get("weather_code"))
        daily = []
        daily_block = payload.get("daily", {})
        for index, day in enumerate(daily_block.get("time", [])):
            day_desc, day_emoji = describe_weather_code((daily_block.get("weather_code") or [None])[index])
            daily.append({
                "date": day,
                "description": day_desc,
                "emoji": day_emoji,
                "max": (daily_block.get("temperature_2m_max") or [None])[index],
                "min": (daily_block.get("temperature_2m_min") or [None])[index],
            })

        return WeatherResult(
            ok=True,
            location=name,
            temperature=current.get("temperature_2m"),
            apparent=current.get("apparent_temperature"),
            humidity=current.get("relative_humidity_2m"),
            wind=current.get("wind_speed_10m"),
            description=description,
            emoji=emoji,
            daily=daily,
            fetched_at=time.time(),
        )

    # -- cache -------------------------------------------------------------
    def get_weather(self, location: Optional[str] = None, force: bool = False) -> WeatherResult:
        location = (location or self.default_location or "").strip()
        cache_key = location.lower() or "__default__"

        if not location and not force:
            # Fall back to the most recently cached location, if any.
            data = self._store.data
            if isinstance(data, dict) and data:
                location = next(iter(data.values())).get("location", "") if isinstance(next(iter(data.values())), dict) else ""
                cache_key = location.lower() or "__default__"

        with self._lock:
            cached = self._store.data.get(cache_key) if isinstance(self._store.data, dict) else None

        if cached and not force:
            age = time.time() - float(cached.get("fetched_at", 0) or 0)
            if age < self.ttl:
                return WeatherResult.from_dict(cached)

        if not location:
            return WeatherResult(False, detail="no location set; try 'weather in <city>'")

        result = self._fetch(location)
        if result.ok:
            # Stamp the fetch time so caching works for any provider.
            if not result.fetched_at:
                result.fetched_at = time.time()
            self._store.mutate(lambda data: data.__setitem__(cache_key, result.to_dict()))
        elif cached:
            # Serve stale data rather than nothing when the network hiccups.
            stale = WeatherResult.from_dict(cached)
            stale.detail = result.detail
            return stale
        return result

    # -- integrations ------------------------------------------------------
    def summary(self, location: Optional[str] = None) -> str:
        """One-line summary for injection into an LLM prompt."""

        result = self.get_weather(location)
        return result.one_line()

    def handle_text_command(self, text: str) -> Optional[str]:
        """Return a weather reply if ``text`` is a weather question, else None."""

        if not text:
            return None
        lowered = text.lower().strip()
        if "weather" not in lowered and "temperature" not in lowered and "forecast" not in lowered:
            return None

        location = None
        for marker in (" in ", " for ", " at "):
            if marker in lowered:
                location = lowered.split(marker, 1)[1].strip().strip("?.!").split(" on ")[0].strip()
                break
        location = location or self.default_location

        result = self.get_weather(location)
        if not result.ok:
            return "🌦️ I couldn't get the weather{0} ({1}).".format(
                " for {0}".format(location) if location else "", result.detail
            )
        return "🌦️ {0}".format(result.one_line())

    def status(self) -> Dict[str, Any]:
        return {
            "default_location": self.default_location,
            "cache_ttl": self.ttl,
            "has_requests": requests is not None,
        }


_service_singleton: Optional[WeatherService] = None
_lock = threading.Lock()


def get_weather_service() -> WeatherService:
    global _service_singleton
    if _service_singleton is None:
        with _lock:
            if _service_singleton is None:
                _service_singleton = WeatherService()
    return _service_singleton
