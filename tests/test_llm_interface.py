"""Tests for the centralised LLM interface (including the local provider)."""

import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_llmiface_"))

from utils.llm_interface import LLMInterface


class FakeManager:
    def __init__(self):
        self.last_messages = None

    def generate(self, messages, **params):
        self.last_messages = messages
        return "local reply"

    def status(self):
        return {"backend": "auto", "providers": [{"name": "local", "health": True}]}


class TestLocalProvider(unittest.TestCase):
    def test_local_uses_provider_chain(self):
        manager = FakeManager()
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "local"}), \
             mock.patch("utils.llm_provider.get_llm_manager", lambda: manager):
            out = LLMInterface.generate_response("hello", context=[{"role": "user", "content": "hi"}])
        self.assertEqual(out, "local reply")
        # system + context + user
        self.assertEqual(manager.last_messages[0]["role"], "system")
        self.assertEqual(manager.last_messages[-1]["content"], "hello")

    def test_unknown_provider_falls_back_to_local(self):
        manager = FakeManager()
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "totally-made-up"}), \
             mock.patch("utils.llm_provider.get_llm_manager", lambda: manager):
            out = LLMInterface.generate_response("hi")
        self.assertEqual(out, "local reply")

    def test_local_failure_reports_error(self):
        def boom():
            raise RuntimeError("no model")

        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "local"}), \
             mock.patch("utils.llm_provider.get_llm_manager", boom):
            out = LLMInterface.generate_response("hi")
        self.assertTrue(out.startswith("Error:"))


class TestIntrospection(unittest.TestCase):
    def test_available_providers(self):
        self.assertIn("local", LLMInterface.available_providers())
        self.assertIn("ollama", LLMInterface.available_providers())

    def test_provider_status_shape(self):
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "local"}), \
             mock.patch("utils.llm_provider.get_llm_manager", FakeManager):
            status = LLMInterface.provider_status()
        self.assertEqual(status["provider"], "local")
        self.assertIn("reachable", status)


if __name__ == "__main__":
    unittest.main()
