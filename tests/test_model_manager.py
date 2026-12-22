"""Tests for the local model manager and its load/unload HTTP surface."""

import json
import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_model_"))

from utils import model_manager, local_llm_server


class FakeProvider:
    name = "fake"

    def __init__(self, model_path="", is_loaded=True):
        self.model_path = model_path
        self.is_loaded = is_loaded

    def available(self):
        return True

    def load(self):
        self.is_loaded = True

    def unload(self):
        self.is_loaded = False

    def generate(self, messages, **params):
        return "fake:" + (messages[-1]["content"] if messages else "")


def _reset_state():
    model_manager._LOADED.clear()
    model_manager._STORE = None


class TestScanAvailableModels(unittest.TestCase):
    def setUp(self):
        _reset_state()
        self._saved_dir = os.environ.get("LLM_MODELS_DIR")
        self._saved_path = os.environ.get("LLM_MODEL_PATH")
        self._saved_json = os.environ.get("LLM_MODELS_JSON")
        self._saved_gguf = os.environ.get("LLAMA_CPP_MODEL")
        os.environ.pop("LLM_MODEL_PATH", None)
        os.environ.pop("LLM_MODELS_JSON", None)
        os.environ.pop("LLAMA_CPP_MODEL", None)

        self.tmp = tempfile.mkdtemp(prefix="zwaif_models_")
        os.makedirs(os.path.join(self.tmp, "MyModel"))
        with open(os.path.join(self.tmp, "MyModel", "config.json"), "w", encoding="utf-8") as handle:
            handle.write("{}")
        with open(os.path.join(self.tmp, "tiny.gguf"), "w", encoding="utf-8") as handle:
            handle.write("")
        os.environ["LLM_MODELS_DIR"] = self.tmp

    def tearDown(self):
        for name, value in (
            ("LLM_MODELS_DIR", self._saved_dir),
            ("LLM_MODEL_PATH", self._saved_path),
            ("LLM_MODELS_JSON", self._saved_json),
            ("LLAMA_CPP_MODEL", self._saved_gguf),
        ):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    def test_discovers_hf_dir_and_gguf(self):
        names = {entry["name"]: entry for entry in model_manager.scan_available_models()}
        self.assertIn("MyModel", names)
        self.assertEqual(names["MyModel"]["backend"], "transformers")
        self.assertIn("tiny", names)
        self.assertEqual(names["tiny"]["backend"], "llamacpp")

    def test_configured_registry_is_included(self):
        os.environ["LLM_MODELS_JSON"] = json.dumps([{"name": "alpha", "path": "/m/a"}])
        names = {entry["name"] for entry in model_manager.scan_available_models()}
        self.assertIn("alpha", names)


class TestLoadAndUnload(unittest.TestCase):
    def setUp(self):
        _reset_state()
        self._patched = mock.patch.object(
            model_manager, "_build_provider", lambda *a, **k: FakeProvider()
        )
        self._patched.start()

    def tearDown(self):
        self._patched.stop()
        _reset_state()

    def test_load_activates_and_lists(self):
        result = model_manager.load_model(name="brain", path="/models/brain")
        self.assertTrue(result["ok"])
        self.assertEqual(model_manager.active_name(), "brain")
        self.assertIsNotNone(model_manager.get_active_provider())
        loaded = model_manager.loaded_models()
        self.assertEqual(loaded[0]["name"], "brain")
        self.assertTrue(loaded[0]["is_loaded"])

    def test_load_without_path_fails_cleanly(self):
        result = model_manager.load_model(name="", path="")
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    def test_unload_clears_active(self):
        model_manager.load_model(name="brain", path="/models/brain")
        self.assertTrue(model_manager.unload_model("brain"))
        self.assertIsNone(model_manager.get_active_provider())
        self.assertEqual(model_manager.active_name(), "")

    def test_set_active_requires_loaded(self):
        self.assertFalse(model_manager.set_active("nope"))
        model_manager.load_model(name="brain", path="/models/brain")
        self.assertTrue(model_manager.set_active("brain"))

    def test_status_shape(self):
        model_manager.load_model(name="brain", path="/models/brain")
        status = model_manager.status()
        self.assertEqual(status["active"], "brain")
        self.assertIn("available", status)
        self.assertIn("api_server", status)


class TestLoadRouteUsesManager(unittest.TestCase):
    def setUp(self):
        _reset_state()

    def tearDown(self):
        _reset_state()

    def test_request_chat_completion_prefers_active_model(self):
        from utils import llm_provider

        provider = FakeProvider()
        model_manager._LOADED["brain"] = provider
        model_manager._persist_selection("brain", {"path": "/m/b", "backend": "transformers"})
        out = llm_provider.request_chat_completion({"messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(out, "fake:hi")


class TestHttpModelRoutes(unittest.TestCase):
    def setUp(self):
        _reset_state()

    def tearDown(self):
        _reset_state()

    def _client(self):
        try:
            return local_llm_server.create_app().test_client()
        except Exception as exc:
            self.skipTest("flask unavailable: {0}".format(exc))

    def test_available_endpoint(self):
        client = self._client()
        with mock.patch.object(
            model_manager, "scan_available_models",
            lambda: [{"name": "x", "path": "/m/x", "backend": "transformers", "device": "auto", "source": "test"}],
        ):
            data = client.get("/v1/models/available").get_json()
        self.assertEqual(data["data"][0]["name"], "x")

    def test_load_endpoint_reports_result(self):
        client = self._client()
        with mock.patch.object(
            model_manager, "load_model",
            lambda **kwargs: {"ok": True, "name": "beta", "path": "/m/b", "backend": "transformers", "loaded": True, "error": None},
        ):
            response = client.post("/v1/models/load", json={"name": "beta"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["ok"])

    def test_load_endpoint_reports_failure_as_400(self):
        client = self._client()
        with mock.patch.object(
            model_manager, "load_model",
            lambda **kwargs: {"ok": False, "name": "beta", "path": "", "backend": None, "loaded": False, "error": "boom"},
        ):
            response = client.post("/v1/models/load", json={"name": "beta"})
        self.assertEqual(response.status_code, 400)

    def test_unload_endpoint(self):
        client = self._client()
        with mock.patch.object(model_manager, "unload_model", lambda name=None: True):
            response = client.post("/v1/models/unload", json={"name": "beta"})
        self.assertTrue(response.get_json()["ok"])


if __name__ == "__main__":
    unittest.main()
