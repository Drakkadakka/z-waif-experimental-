"""Tests for co-host / twin banter."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_cohost_"))

from utils.cohost_banter import CoHostManager, Cohost
from utils.persistence import JsonStore


def _manager():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_cohost_"), "c.json"))
    return CoHostManager(store, generate_fn=lambda prompt, speaker: "line from {0}".format(speaker))


class TestManagement(unittest.TestCase):
    def test_add_list_remove(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        self.assertEqual([c.name for c in manager.list_cohosts()], ["twin"])
        self.assertTrue(manager.remove_cohost("twin"))
        self.assertFalse(manager.remove_cohost("twin"))

    def test_persistence(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_cohost_"), "c.json"))
        CoHostManager(store).add_cohost(Cohost(name="duo", card_name="duo"))
        reopened = CoHostManager(store)
        self.assertEqual([c.name for c in reopened.list_cohosts()], ["duo"])


class TestBanter(unittest.TestCase):
    def test_banter_alternates_speakers(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        transcript = manager.banter(turns=2)
        self.assertEqual(len(transcript), 4)
        # primary then cohost, repeated
        self.assertEqual([e["role"] for e in transcript], ["primary", "cohost", "primary", "cohost"])
        self.assertTrue(all(e["text"] for e in transcript))

    def test_banter_without_cohost(self):
        self.assertEqual(_manager().banter(), [])

    def test_transcript_text(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        text = CoHostManager.transcript_text(manager.banter(turns=1))
        self.assertIn(":", text)

    def test_speak_fn_called(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        spoken = []
        manager.set_speak_fn(lambda speaker, text: spoken.append(speaker))
        manager.banter(turns=1)
        self.assertTrue(spoken)

    def test_generation_failure_stops(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_cohost_"), "c.json"))
        manager = CoHostManager(store, generate_fn=lambda prompt, speaker: (_ for _ in ()).throw(RuntimeError("x")))
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        self.assertEqual(manager.banter(turns=2), [])


class TestAvatars(unittest.TestCase):
    def test_spawn_avatars_returns_results(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin", avatar_item="twin.model3.json"))
        results = manager.spawn_avatars()
        self.assertEqual(len(results), 1)

    def test_spawn_skips_without_item(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin", card_name="twin"))
        self.assertEqual(manager.spawn_avatars(), [])


class TestStatus(unittest.TestCase):
    def test_status(self):
        manager = _manager()
        manager.add_cohost(Cohost(name="twin"))
        self.assertEqual(manager.status()["count"], 1)


if __name__ == "__main__":
    unittest.main()
