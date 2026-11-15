"""Tests for the Weather Integration module (network-free via patched fetch)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_weather_"))

from utils.persistence import JsonStore
from utils.weather import WeatherResult, WeatherService, describe_weather_code


class TestDescriptions(unittest.TestCase):
    def test_known_code(self):
        desc, emoji = describe_weather_code(0)
        self.assertEqual(desc, "clear sky")
        self.assertEqual(emoji, "☀️")

    def test_unknown_code(self):
        self.assertEqual(describe_weather_code(1234)[0], "unknown")
        self.assertEqual(describe_weather_code(None)[0], "unknown")


class TestResult(unittest.TestCase):
    def test_one_line(self):
        result = WeatherResult(ok=True, location="Paris", temperature=18.0, humidity=50.0, wind=10.0,
                               description="clear sky", emoji="☀️")
        line = result.one_line()
        self.assertIn("Paris", line)
        self.assertIn("18", line)

    def test_one_line_unavailable(self):
        self.assertIn("unavailable", WeatherResult(ok=False, detail="x").one_line())

    def test_roundtrip(self):
        result = WeatherResult(ok=True, location="Rome", temperature=20.0)
        clone = WeatherResult.from_dict(result.to_dict())
        self.assertEqual(clone.location, "Rome")
        self.assertEqual(clone.temperature, 20.0)


class _FakeService(WeatherService):
    """Weather service whose network fetch is replaced with a counter."""

    def __init__(self, store):
        super().__init__(store)
        self.calls = 0
        self.ttl = 10_000

    def _fetch(self, location):
        self.calls += 1
        return WeatherResult(ok=True, location=location or "here", temperature=15.0,
                             description="cloudy", emoji="☁️")


class TestWeatherService(unittest.TestCase):
    def setUp(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_weather_"), "w.json"))
        self.service = _FakeService(store)

    def test_cache_prevents_refetch(self):
        first = self.service.get_weather("London")
        second = self.service.get_weather("London")
        self.assertTrue(first.ok)
        self.assertEqual(self.service.calls, 1)
        self.assertEqual(second.temperature, 15.0)

    def test_force_refetches(self):
        self.service.get_weather("London")
        self.service.get_weather("London", force=True)
        self.assertEqual(self.service.calls, 2)

    def test_command_returns_reply(self):
        reply = self.service.handle_text_command("what's the weather in Paris?")
        self.assertTrue(reply.startswith("🌦️"))

    def test_command_ignores_plain_chat(self):
        self.assertIsNone(self.service.handle_text_command("hello there"))

    def test_no_location_is_error_without_default(self):
        result = self.service.get_weather(None, force=True)
        self.assertFalse(result.ok)


if __name__ == "__main__":
    unittest.main()
