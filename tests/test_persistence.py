"""Tests for the atomic JSON persistence layer."""

import json
import os
import tempfile
import threading
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_persist_"))

from utils.persistence import JsonListStore, JsonStore, default_data_dir, resolve_data_path


class TestJsonStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="zwaif_store_")
        self.path = os.path.join(self.tmp, "store.json")

    def test_default_and_roundtrip(self):
        store = JsonStore(self.path)
        self.assertEqual(store.data, {})
        store.set("a", 1)
        store.set("b", {"nested": [1, 2, 3]})

        reloaded = JsonStore(self.path)
        self.assertEqual(reloaded.get("a"), 1)
        self.assertEqual(reloaded.get("b"), {"nested": [1, 2, 3]})

    def test_mutate_returns_value_and_persists(self):
        store = JsonStore(self.path)
        store.mutate(lambda data: data.setdefault("items", []).append("x"))
        store.mutate(lambda data: data.setdefault("items", []).append("y"))
        self.assertEqual(JsonStore(self.path).get("items"), ["x", "y"])

    def test_transaction_rollback_on_error(self):
        store = JsonStore(self.path)
        store.set("keep", 1)
        with self.assertRaises(ValueError):
            with store.transaction() as data:
                data["keep"] = 2
                raise ValueError("boom")
        # Both the on-disk and the in-memory view are rolled back.
        self.assertEqual(JsonStore(self.path).get("keep"), 1)
        self.assertEqual(store.get("keep"), 1)

    def test_recovers_from_corrupt_file(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{ this is not json")
        store = JsonStore(self.path)
        self.assertEqual(store.data, {})
        backups = [f for f in os.listdir(self.tmp) if ".corrupt." in f]
        self.assertTrue(backups)

    def test_sets_are_sorted_on_serialize(self):
        store = JsonStore(self.path)
        store.set("tags", {"b", "a", "c"})
        self.assertEqual(JsonStore(self.path).get("tags"), ["a", "b", "c"])

    def test_thread_safety_under_contention(self):
        store = JsonStore(self.path)
        store.set("counter", 0)

        def worker():
            for _ in range(100):
                store.mutate(lambda data: data.__setitem__("counter", data["counter"] + 1))

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(JsonStore(self.path).get("counter"), 800)


class TestJsonListStore(unittest.TestCase):
    def test_append(self):
        path = os.path.join(tempfile.mkdtemp(prefix="zwaif_list_"), "list.json")
        store = JsonListStore(path)
        store.append({"a": 1})
        store.append({"a": 2})
        self.assertEqual(JsonListStore(path).data, [{"a": 1}, {"a": 2}])


class TestHelpers(unittest.TestCase):
    def test_resolve_data_path(self):
        path = resolve_data_path("nested", "file.json")
        self.assertTrue(path.endswith(os.path.join("nested", "file.json")))
        self.assertTrue(os.path.isdir(os.path.dirname(path)))

    def test_default_data_dir_is_string(self):
        self.assertIsInstance(default_data_dir(), str)


if __name__ == "__main__":
    unittest.main()
