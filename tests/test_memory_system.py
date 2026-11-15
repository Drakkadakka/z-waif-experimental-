"""Tests for the memory categorization / priority / pruning system."""

import os
import tempfile
import time
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_memory_"))

from utils.memory_system import (
    CATEGORY_EVENT,
    CATEGORY_LORE,
    PRIORITY_CRITICAL,
    MemorySystem,
    PrunePolicy,
    _priority_for,
)
from utils.persistence import JsonStore


def _system(policy=None):
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_mem_"), "mem.json"))
    return MemorySystem(store, policy)


class TestPriorities(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(_priority_for(0.9, False), PRIORITY_CRITICAL)
        self.assertEqual(_priority_for(0.7, False), "high")
        self.assertEqual(_priority_for(0.5, False), "normal")
        self.assertEqual(_priority_for(0.1, False), "low")

    def test_pinned_is_critical(self):
        self.assertEqual(_priority_for(0.01, True), PRIORITY_CRITICAL)


class TestAddAndRead(unittest.TestCase):
    def test_add_and_counts(self):
        system = _system()
        item = system.add_memory("alice", "I love minecraft", category=CATEGORY_EVENT, importance=0.6)
        self.assertIsNotNone(item)
        counts = system.counts()
        self.assertEqual(counts["event"], 1)
        self.assertEqual(counts["_total"], 1)

    def test_empty_content_ignored(self):
        self.assertIsNone(_system().add_memory("alice", "   "))

    def test_by_subject_and_category(self):
        system = _system()
        system.add_memory("alice", "likes cats", category=CATEGORY_LORE)
        system.add_memory("alice", "went to the store", category=CATEGORY_EVENT)
        system.add_memory("bob", "likes dogs", category=CATEGORY_LORE)
        self.assertEqual(len(system.by_subject("alice")), 2)
        self.assertEqual(len(system.by_subject("alice", CATEGORY_LORE)), 1)
        self.assertEqual(len(system.by_subject("bob")), 1)

    def test_forget_and_pin(self):
        system = _system()
        item = system.add_memory("alice", "secret")
        self.assertTrue(system.pin(item.id, True))
        self.assertEqual(system.get(item.id).priority(), PRIORITY_CRITICAL)
        self.assertTrue(system.forget(item.id))
        self.assertIsNone(system.get(item.id))
        self.assertFalse(system.forget("missing"))

    def test_persistence_across_instances(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_mem_"), "mem.json"))
        first = MemorySystem(store)
        first.add_memory("alice", "remember me")
        second = MemorySystem(store)
        self.assertEqual(second.counts()["_total"], 1)


class TestRecall(unittest.TestCase):
    def setUp(self):
        self.system = _system()
        self.system.add_memory("alice", "I love minecraft and building", tags=["minecraft"])
        self.system.add_memory("alice", "my favourite food is pizza")

    def test_relevant_match(self):
        results = self.system.recall("minecraft")
        self.assertTrue(results)
        self.assertIn("minecraft", results[0].content)

    def test_no_match(self):
        self.assertEqual(self.system.recall("quantum physics"), [])

    def test_subject_filter(self):
        self.assertEqual(self.system.recall("pizza", subject="bob"), [])

    def test_recall_updates_access_count(self):
        self.system.recall("minecraft")
        item = self.system.recall("minecraft")[0]
        self.assertGreaterEqual(item.access_count, 1)


class TestScoring(unittest.TestCase):
    def test_importance_and_recency(self):
        system = _system()
        high = system.add_memory("a", "important", importance=0.95)
        low = system.add_memory("a", "trivial", importance=0.1)
        now = time.time()
        self.assertGreater(high.score(now), low.score(now))

    def test_frequency_raises_score(self):
        system = _system()
        item = system.add_memory("a", "thing", importance=0.5)
        before = item.score()
        for _ in range(5):
            item.touch()
        self.assertGreater(item.score(), before)


class TestPruning(unittest.TestCase):
    def test_expired_removed(self):
        system = _system()
        item = system.add_memory("a", "old", category=CATEGORY_LORE)
        store = system._store
        with store.transaction() as data:
            data[item.id]["expires_at"] = time.time() - 10
        removed = system.prune()
        self.assertEqual(removed["expired"], 1)
        self.assertEqual(system.counts()["_total"], 0)

    def test_aged_removed(self):
        system = _system()
        item = system.add_memory("a", "ancient", category=CATEGORY_EVENT, importance=0.9)
        with system._store.transaction() as data:
            data[item.id]["created_at"] = time.time() - 100 * 86400
        removed = system.prune()
        self.assertEqual(removed["aged"], 1)

    def test_low_importance_removed(self):
        system = _system()
        system.add_memory("a", "meh", category=CATEGORY_LORE, importance=0.05)
        removed = system.prune()
        self.assertEqual(removed["low_importance"], 1)

    def test_pinned_survives(self):
        system = _system()
        system.add_memory("a", "keep me", category=CATEGORY_LORE, importance=0.05, pinned=True)
        removed = system.prune()
        self.assertEqual(removed["low_importance"], 0)
        self.assertEqual(system.counts()["_total"], 1)

    def test_capacity_limit(self):
        policy = PrunePolicy(max_items_total=3, max_items_per_subject=1000, min_importance=0.0)
        system = _system(policy)
        for index in range(6):
            system.add_memory("user{0}".format(index), "fact {0}".format(index), category=CATEGORY_LORE, importance=0.9)
        self.assertLessEqual(system.counts()["_total"], 3)

    def test_stats_shape(self):
        system = _system()
        system.add_memory("a", "x", category=CATEGORY_EVENT)
        stats = system.stats()
        self.assertEqual(stats["total"], 1)
        self.assertIn("by_category", stats)
        self.assertIn("by_priority", stats)


if __name__ == "__main__":
    unittest.main()
