"""Tests for the multi-model local LLM API server."""

import json
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_server_"))

from utils import local_llm_server


class FakeEngine:
    def __init__(self, tag):
        self.tag = tag
        self.is_loaded = True

    def available(self):
        return True

    def generate(self, messages, **params):
        return "{0}:{1}".format(self.tag, messages[-1]["content"] if messages else "")


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.get("LLM_MODELS_JSON")
        os.environ["LLM_MODELS_JSON"] = json.dumps([
            {"name": "alpha", "path": "/models/alpha"},
            {"name": "beta", "path": "/models/beta"},
        ])
        os.environ["LLM_MODEL_PATH"] = "/models/default"

    def tearDown(self):
        if self._saved is None:
            os.environ.pop("LLM_MODELS_JSON", None)
        else:
            os.environ["LLM_MODELS_JSON"] = self._saved

    def test_configured_models(self):
        models = local_llm_server.configured_models()
        self.assertIn("alpha", models)
        self.assertIn("beta", models)
        self.assertIn("default", models)

    def test_resolve_model(self):
        self.assertEqual(local_llm_server.resolve_model("alpha"), "alpha")
        self.assertEqual(local_llm_server.resolve_model("unknown"), "default")
        self.assertEqual(local_llm_server.resolve_model("/models/beta"), "beta")
        self.assertEqual(local_llm_server.resolve_model(None), "default")


class TestGenerationRouting(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.get("LLM_MODELS_JSON")
        os.environ["LLM_MODELS_JSON"] = json.dumps([{"name": "alpha", "path": "/m/a"}])
        self._engines = dict(local_llm_server._ENGINES)
        local_llm_server._ENGINES.clear()
        local_llm_server._ENGINES["default"] = FakeEngine("default")
        local_llm_server._ENGINES["alpha"] = FakeEngine("alpha")

    def tearDown(self):
        local_llm_server._ENGINES.clear()
        local_llm_server._ENGINES.update(self._engines)
        if self._saved is None:
            os.environ.pop("LLM_MODELS_JSON", None)
        else:
            os.environ["LLM_MODELS_JSON"] = self._saved

    def test_routes_by_model(self):
        out = local_llm_server.generate_reply({"model": "alpha", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(out, "alpha:hi")

    def test_falls_back_to_default(self):
        out = local_llm_server.generate_reply({"model": "nope", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(out, "default:hi")

    def test_engine_cached_per_model(self):
        local_llm_server._ENGINES.clear()
        first = local_llm_server._get_engine("default")
        second = local_llm_server._get_engine("default")
        self.assertIs(first, second)


class TestHttpLayer(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.get("LLM_MODELS_JSON")
        os.environ["LLM_MODELS_JSON"] = json.dumps([{"name": "alpha", "path": "/m/a"}, {"name": "beta", "path": "/m/b"}])

    def tearDown(self):
        if self._saved is None:
            os.environ.pop("LLM_MODELS_JSON", None)
        else:
            os.environ["LLM_MODELS_JSON"] = self._saved

    def test_models_endpoint_lists_all(self):
        try:
            app = local_llm_server.create_app()
        except Exception as exc:
            self.skipTest("flask unavailable: {0}".format(exc))
        client = app.test_client()
        data = client.get("/v1/models").get_json()
        ids = [entry["id"] for entry in data["data"]]
        self.assertIn("alpha", ids)
        self.assertIn("beta", ids)

    def test_health_lists_models(self):
        try:
            app = local_llm_server.create_app()
        except Exception as exc:
            self.skipTest("flask unavailable: {0}".format(exc))
        client = app.test_client()
        data = client.get("/health").get_json()
        self.assertIn("alpha", data["models"])


if __name__ == "__main__":
    unittest.main()
