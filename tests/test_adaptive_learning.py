"""Tests for the adaptive learning module."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_adaptive_"))

from utils.adaptive_learning import AdaptiveLearner, normalize_rating
from utils.persistence import JsonStore


def _learner():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_adapt_"), "a.json"))
    return AdaptiveLearner(store)


class TestNormalizeRating(unittest.TestCase):
    def test_zero_to_one(self):
        self.assertEqual(normalize_rating(0.5), 0.5)

    def test_zero_to_five(self):
        self.assertEqual(normalize_rating(5), 1.0)
        self.assertEqual(normalize_rating(2.5), 0.5)

    def test_minus_one_to_one(self):
        self.assertEqual(normalize_rating(-1), 0.0)
        self.assertEqual(normalize_rating(1), 1.0)


class TestLearner(unittest.TestCase):
    def test_defaults_without_data(self):
        adjustments = _learner().adjustments()
        self.assertEqual(adjustments.preferred_length, "medium")
        self.assertEqual(adjustments.temperature_offset, 0.0)

    def test_global_rating(self):
        learner = _learner()
        learner.record_feedback("u", 5)
        learner.record_feedback("u", 5)
        self.assertAlmostEqual(learner.adjustments().global_rating, 1.0, places=2)

    def test_low_ratings_increase_variety(self):
        learner = _learner()
        for _ in range(4):
            learner.record_feedback("u", 0.1)
        self.assertGreater(learner.adjustments().temperature_offset, 0)

    def test_high_ratings_hold_style(self):
        learner = _learner()
        for _ in range(4):
            learner.record_feedback("u", 5)
        self.assertLessEqual(learner.adjustments().temperature_offset, 0)

    def test_topic_boosts(self):
        learner = _learner()
        # game topic rated well, chores rated poorly.
        for _ in range(3):
            learner.record_feedback("u", 1.0, tags=["game"])
            learner.record_feedback("u", 0.1, tags=["chores"])
        boosts = learner.adjustments().topic_boosts
        self.assertGreater(boosts.get("game", 0), boosts.get("chores", 0))

    def test_preferred_length_short(self):
        learner = _learner()
        for _ in range(5):
            learner.record_signal("message_length", 2)
        self.assertEqual(learner.adjustments().preferred_length, "short")

    def test_preferred_length_detailed(self):
        learner = _learner()
        for _ in range(5):
            learner.record_signal("message_length", 40)
        self.assertEqual(learner.adjustments().preferred_length, "detailed")

    def test_suggestions_and_status(self):
        learner = _learner()
        learner.record_feedback("u", 4)
        self.assertTrue(learner.suggestions())
        self.assertIn("preferred_length", learner.status())


if __name__ == "__main__":
    unittest.main()
