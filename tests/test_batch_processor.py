"""Tests for batch conversation processing."""

import json
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_batch_"))

from utils.batch_processor import BatchProcessor


def _processor():
    return BatchProcessor(generate_fn=lambda messages: "reply to: " + messages[-1]["content"])


class TestProcess(unittest.TestCase):
    def test_process_returns_outputs(self):
        result = _processor().process(["hello", "world"])
        self.assertEqual(result.succeeded, 2)
        self.assertEqual(result.items[0].output, "reply to: hello")

    def test_order_preserved_with_concurrency(self):
        result = _processor().process(["a", "b", "c", "d"], concurrency=4)
        self.assertEqual([item.input for item in result.items], ["a", "b", "c", "d"])

    def test_errors_captured(self):
        def flaky(messages):
            if messages[-1]["content"] == "bad":
                raise RuntimeError("nope")
            return "ok"

        result = BatchProcessor(generate_fn=flaky).process(["good", "bad"])
        self.assertEqual(result.succeeded, 1)
        self.assertEqual(result.failed, 1)
        self.assertIn("nope", result.items[1].error)

    def test_progress_callback(self):
        seen = []
        _processor().process(["a", "b", "c"], on_progress=lambda done, total: seen.append((done, total)))
        self.assertEqual(seen[-1], (3, 3))

    def test_stats(self):
        stats = _processor().process(["a", "b"]).stats()
        self.assertEqual(stats["total"], 2)
        self.assertIn("average_seconds", stats)

    def test_system_prompt_prepended(self):
        captured = {}

        def capture(messages):
            captured["messages"] = messages
            return "x"

        BatchProcessor(generate_fn=capture, system_prompt="Be nice").process(["hi"])
        self.assertEqual(captured["messages"][0]["role"], "system")
        self.assertEqual(captured["messages"][-1]["content"], "hi")


class TestConversations(unittest.TestCase):
    def test_process_conversations(self):
        conversations = [
            [{"role": "user", "content": "one"}],
            [{"role": "user", "content": "two"}],
        ]
        result = _processor().process_conversations(conversations)
        self.assertEqual(result.succeeded, 2)


class TestFileIO(unittest.TestCase):
    def test_read_txt(self):
        path = os.path.join(tempfile.mkdtemp(prefix="zwaif_batch_"), "in.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("first\n\nsecond\n")
        self.assertEqual(BatchProcessor.read_inputs(path), ["first", "second"])

    def test_read_jsonl(self):
        path = os.path.join(tempfile.mkdtemp(prefix="zwaif_batch_"), "in.jsonl")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"content": "a"}) + "\n")
            handle.write(json.dumps({"content": "b"}) + "\n")
        self.assertEqual(BatchProcessor.read_inputs(path), ["a", "b"])

    def test_export_json(self):
        result = _processor().process(["hi"])
        path = BatchProcessor.export(result, fmt="json", destination=os.path.join(tempfile.mkdtemp(prefix="zwaif_batch_"), "out.json"))
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
        self.assertEqual(len(payload["items"]), 1)

    def test_export_markdown(self):
        result = _processor().process(["hi"])
        path = BatchProcessor.export(result, fmt="markdown", destination=os.path.join(tempfile.mkdtemp(prefix="zwaif_batch_"), "out.md"))
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("# Batch Conversation Export", content)

    def test_export_invalid(self):
        with self.assertRaises(ValueError):
            BatchProcessor.export(_processor().process(["hi"]), fmt="xml")


if __name__ == "__main__":
    unittest.main()
