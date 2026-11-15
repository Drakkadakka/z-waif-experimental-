"""Tests for the Calendar Sync module (ICS parsing + upcoming events)."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_calendar_"))

from utils.calendar_sync import CalendarService, parse_ics
from utils.persistence import JsonStore

SAMPLE_ICS = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:Team Meeting
DTSTART:20990101T100000
DTEND:20990101T110000
LOCATION:Room 1
DESCRIPTION:Weekly sync
END:VEVENT
BEGIN:VEVENT
SUMMARY:Holiday
DTSTART;VALUE=DATE:20990102
END:VEVENT
END:VCALENDAR
"""


class TestParseIcs(unittest.TestCase):
    def test_parses_two_events(self):
        events = parse_ics(SAMPLE_ICS)
        self.assertEqual(len(events), 2)

    def test_timed_event_fields(self):
        event = parse_ics(SAMPLE_ICS)[0]
        self.assertEqual(event.summary, "Team Meeting")
        self.assertEqual(event.start, datetime(2099, 1, 1, 10, 0))
        self.assertEqual(event.end, datetime(2099, 1, 1, 11, 0))
        self.assertFalse(event.all_day)
        self.assertEqual(event.location, "Room 1")

    def test_all_day_event(self):
        event = parse_ics(SAMPLE_ICS)[1]
        self.assertTrue(event.all_day)
        self.assertEqual(event.start, datetime(2099, 1, 2, 0, 0))

    def test_folded_lines(self):
        folded = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Long \n Title\nDTSTART:20990101T090000\nEND:VEVENT\nEND:VCALENDAR"
        events = parse_ics(folded)
        self.assertEqual(events[0].summary, "Long Title")


def _write_ics(directory, body):
    path = os.path.join(directory, "cal.ics")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(body)
    return path


class TestCalendarService(unittest.TestCase):
    def _service(self, ics_path=None, sources=None):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_cal_"), "c.json"))
        service = CalendarService(store)
        if sources is not None:
            service.sources = sources
        elif ics_path is not None:
            service.sources = [{"kind": "file", "value": ics_path}]
        return service

    def test_upcoming_events(self):
        directory = tempfile.mkdtemp(prefix="zwaif_cal_")
        soon = (datetime.now() + timedelta(days=1)).strftime("%Y%m%dT%H%M%S")
        soon_end = (datetime.now() + timedelta(days=1, hours=1)).strftime("%Y%m%dT%H%M%S")
        ics = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Dentist\nDTSTART:{0}\nDTEND:{1}\nEND:VEVENT\nEND:VCALENDAR"
               .format(soon, soon_end))
        service = self._service(ics_path=_write_ics(directory, ics))
        events = service.upcoming_events(days=7)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].summary, "Dentist")

    def test_past_events_excluded(self):
        directory = tempfile.mkdtemp(prefix="zwaif_cal_")
        past = (datetime.now() - timedelta(days=2)).strftime("%Y%m%dT%H%M%S")
        ics = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Old\nDTSTART:{0}\nEND:VEVENT\nEND:VCALENDAR".format(past)
        service = self._service(ics_path=_write_ics(directory, ics))
        self.assertEqual(service.upcoming_events(days=7), [])

    def test_command_lists_events(self):
        directory = tempfile.mkdtemp(prefix="zwaif_cal_")
        soon = (datetime.now() + timedelta(days=1)).strftime("%Y%m%dT%H%M%S")
        ics = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Call\nDTSTART:{0}\nEND:VEVENT\nEND:VCALENDAR".format(soon)
        service = self._service(ics_path=_write_ics(directory, ics))
        reply = service.handle_text_command("what's on my calendar?")
        self.assertIn("📅", reply)
        self.assertIn("Call", reply)

    def test_command_without_sources(self):
        service = self._service(sources=[])
        self.assertIn("No calendar", service.handle_text_command("calendar"))

    def test_plain_chat_ignored(self):
        service = self._service(sources=[])
        self.assertIsNone(service.handle_text_command("how are you today?"))

    def test_summary(self):
        service = self._service(sources=[])
        self.assertIn("No upcoming events", service.summary())


if __name__ == "__main__":
    unittest.main()
