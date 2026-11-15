"""Tests for the character-driven behaviour engine."""

import os
import random
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_beh_"))

from utils.character_card import CharacterCard
from utils.persistence import JsonStore
from utils.streamer_behaviors import (
    ALL_BEHAVIORS,
    BANTER,
    ROAST,
    BehaviorDirector,
    MoodState,
    ViewerEvent,
    normalize_event,
)


def _director(seed=0):
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_beh_"), "b.json"))
    card = CharacterCard.from_dict({"name": "Test", "personality": "playful and mischievous and chaotic"})
    return BehaviorDirector(store, card=card, rng=random.Random(seed))


class TestMood(unittest.TestCase):
    def test_apply_and_clamp(self):
        mood = MoodState(happiness=0.9)
        mood.apply({"happiness": 0.5})
        self.assertEqual(mood.happiness, 1.0)

    def test_decay_toward_baseline(self):
        mood = MoodState(happiness=0.0, energy=0.0, irritation=1.0)
        mood.last_update = mood.last_update - 3600  # an hour ago
        mood.decay()
        self.assertGreater(mood.happiness, 0.0)
        self.assertLess(mood.irritation, 1.0)

    def test_label(self):
        self.assertEqual(MoodState(irritation=0.9).label(), "grumpy")
        self.assertEqual(MoodState(happiness=0.9, energy=0.8).label(), "ecstatic")


class TestEvents(unittest.TestCase):
    def test_normalize(self):
        event = normalize_event("twitch", "subscription", user="bob", amount=5)
        self.assertEqual(event.kind, "sub")

    def test_observe_event_shifts_mood(self):
        director = _director()
        before = director.mood.happiness
        behaviour = director.observe_event(ViewerEvent(kind="donation", amount=100))
        self.assertGreater(director.mood.happiness, before)
        self.assertIn(behaviour.name, ALL_BEHAVIORS)

    def test_spam_increases_irritation(self):
        director = _director()
        before = director.mood.irritation
        director.observe_event(ViewerEvent(kind="spam"))
        self.assertGreater(director.mood.irritation, before)


class TestSelection(unittest.TestCase):
    def test_choose_returns_enabled_behaviour(self):
        director = _director()
        behaviour = director.choose()
        self.assertIsNotNone(behaviour)
        self.assertIn(behaviour.name, ALL_BEHAVIORS)

    def test_cooldown_prevents_immediate_repeat(self):
        director = _director()
        for name in ALL_BEHAVIORS:
            director.set_enabled(name, name == BANTER)
        first = director.choose()
        self.assertIsNotNone(first)
        self.assertIsNone(director.choose())  # only behaviour now on cooldown

    def test_disabled_behaviour_never_chosen(self):
        director = _director()
        for name in ALL_BEHAVIORS:
            director.set_enabled(name, name == ROAST)
        self.assertEqual(director.choose().name, ROAST)

    def test_force(self):
        director = _director()
        behaviour = director.force("hype")
        self.assertEqual(behaviour.name, "hype")
        self.assertIsNone(director.force("not-a-behaviour"))


class TestPromptAndKaraoke(unittest.TestCase):
    def test_prompt_directive_has_mood(self):
        director = _director()
        directive = director.prompt_directive(director.force("banter"))
        self.assertIn("banter", directive.lower())

    def test_karaoke(self):
        director = _director()
        director.karaoke.start("a tune")
        self.assertTrue(director.karaoke.active)
        self.assertIn("karaoke", director.prompt_directive().lower())
        director.karaoke.stop()
        self.assertFalse(director.karaoke.active)

    def test_status(self):
        status = _director().status()
        self.assertIn("mood", status)
        self.assertIn("enabled", status)


class TestPersistence(unittest.TestCase):
    def test_mood_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_beh_"), "b.json"))
        card = CharacterCard.from_dict({"name": "T"})
        first = BehaviorDirector(store, card=card)
        first.mood.happiness = 0.2
        first._persist()
        second = BehaviorDirector(store, card=card)
        self.assertAlmostEqual(second.mood.happiness, 0.2, places=2)


if __name__ == "__main__":
    unittest.main()
