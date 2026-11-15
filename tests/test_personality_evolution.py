"""Tests for dynamic personality evolution."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_persona_"))

from utils.personality_evolution import BASELINE_TRAITS, PersonalityEvolver
from utils.persistence import JsonStore


def _evolver():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_persona_"), "p.json"))
    return PersonalityEvolver(store)


class TestEvolution(unittest.TestCase):
    def test_starts_at_baseline(self):
        evolver = _evolver()
        self.assertEqual(evolver.profile().traits, BASELINE_TRAITS)

    def test_happy_raises_warmth(self):
        evolver = _evolver()
        before = evolver.profile().traits["warmth"]
        evolver.evolve("happy", 0.9)
        self.assertGreaterEqual(evolver.profile().traits["warmth"], before)

    def test_sad_reduces_energy(self):
        evolver = _evolver()
        before = evolver.profile().traits["energy"]
        for _ in range(5):
            evolver.evolve("sad", 1.0)
        self.assertLess(evolver.profile().traits["energy"], before)

    def test_traits_are_bounded(self):
        evolver = _evolver()
        for _ in range(200):
            evolver.evolve("love", 1.0)
        traits = evolver.profile().traits
        self.assertTrue(all(0.0 <= value <= 1.0 for value in traits.values()))

    def test_prompt_block(self):
        self.assertIn("personality", _evolver().prompt_block().lower())

    def test_dominant_trait(self):
        self.assertIn(_evolver().profile().dominant(), BASELINE_TRAITS)


class TestFeedback(unittest.TestCase):
    def test_positive_feedback_reinforces_deviation(self):
        evolver = _evolver()
        for _ in range(10):
            evolver.evolve("playful", 1.0)
        deviations_before = abs(evolver.profile().deviations()["playfulness"])
        evolver.apply_feedback(5)
        deviations_after = abs(evolver.profile().deviations()["playfulness"])
        self.assertGreaterEqual(deviations_after, deviations_before)

    def test_negative_feedback_resets_toward_baseline(self):
        evolver = _evolver()
        for _ in range(20):
            evolver.evolve("love", 1.0)
        deviation_before = abs(evolver.profile().deviations()["warmth"])
        for _ in range(5):
            evolver.apply_feedback(0)
        deviation_after = abs(evolver.profile().deviations()["warmth"])
        self.assertLess(deviation_after, deviation_before)

    def test_persistence(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_persona_"), "p.json"))
        first = PersonalityEvolver(store)
        for _ in range(5):
            first.evolve("excited", 1.0)
        second = PersonalityEvolver(store)
        self.assertEqual(second.profile().traits, first.profile().traits)


if __name__ == "__main__":
    unittest.main()
