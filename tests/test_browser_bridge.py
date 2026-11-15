"""Tests for the browser bridge (context store, ask, and HTTP layer if Flask present)."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_bridge_"))

from utils.browser_bridge import BrowserBridge
from utils.persistence import JsonStore


def _bridge():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_bridge_"), "b.json"))
    return BrowserBridge(store, generate_fn=lambda messages: "answer: " + messages[-1]["content"])


class TestContext(unittest.TestCase):
    def test_set_and_get(self):
        bridge = _bridge()
        bridge.set_context(url="https://example.com", title="Example", selection="hi", text="body text")
        context = bridge.latest_context()
        self.assertEqual(context.url, "https://example.com")
        self.assertEqual(context.title, "Example")

    def test_status(self):
        bridge = _bridge()
        self.assertFalse(bridge.status()["has_context"])
        bridge.set_context(url="https://x.com")
        self.assertTrue(bridge.status()["has_context"])

    def test_persists_latest(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_bridge_"), "b.json"))
        BrowserBridge(store).set_context(url="https://keep.me", title="Keep")
        reopened = BrowserBridge(store)
        self.assertEqual(reopened.latest_context().url, "https://keep.me")

    def test_text_truncated(self):
        bridge = _bridge()
        bridge.set_context(text="x" * 20000)
        self.assertLessEqual(len(bridge.latest_context().text), 6000)


class TestAsk(unittest.TestCase):
    def test_ask_returns_answer(self):
        bridge = _bridge()
        bridge.set_context(url="https://a.com", title="A", text="page")
        result = bridge.ask("what is this?")
        self.assertTrue(result["ok"])
        self.assertIn("answer:", result["answer"])

    def test_ask_includes_selection(self):
        bridge = _bridge()
        captured = {}
        bridge._generate_fn = lambda messages: captured.setdefault("msgs", messages) or "ok"
        bridge.set_context(url="https://a.com", selection="important quote")
        bridge.ask("q")
        joined = " ".join(m["content"] for m in captured["msgs"])
        self.assertIn("important quote", joined)

    def test_ask_error(self):
        bridge = _bridge()
        bridge._generate_fn = lambda messages: (_ for _ in ()).throw(RuntimeError("down"))
        result = bridge.ask("q")
        self.assertFalse(result["ok"])
        self.assertIn("down", result["error"])

    def test_summarize(self):
        bridge = _bridge()
        bridge.set_context(url="https://a.com", text="page")
        self.assertTrue(bridge.summarize()["ok"])


class TestHttpLayer(unittest.TestCase):
    def _client(self):
        try:
            from utils.browser_bridge import create_app
        except Exception as exc:  # Flask missing
            self.skipTest("flask unavailable: {0}".format(exc))
        app = create_app(_bridge())
        return app.test_client()

    def test_health(self):
        client = self._client()
        response = client.get("/health")
        self.assertEqual(response.status_code, 200)

    def test_post_context_and_ask(self):
        client = self._client()
        client.post("/api/context", json={"url": "https://x.com", "title": "X", "text": "body"})
        response = client.post("/api/ask", json={"question": "hi?"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])


if __name__ == "__main__":
    unittest.main()
