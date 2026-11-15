"""Tests for the unified LLM provider layer and fallback orchestration."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_llm_"))

from utils.llm_provider import (
    BaseLLMProvider,
    LLMManager,
    LocalTransformersProvider,
    ProviderError,
    request_chat_completion,
)


class FailingProvider(BaseLLMProvider):
    name = "failing"

    def available(self):
        return True

    def health(self):
        return True

    def generate(self, messages, **params):
        raise ProviderError("nope")


class EchoProvider(BaseLLMProvider):
    name = "echo"

    def __init__(self):
        self.last_params = None
        self.last_messages = None

    def available(self):
        return True

    def health(self):
        return True

    def generate(self, messages, **params):
        self.last_messages = messages
        self.last_params = params
        return "echo: " + messages[-1]["content"]


class EmptyProvider(BaseLLMProvider):
    name = "empty"

    def available(self):
        return True

    def health(self):
        return True

    def generate(self, messages, **params):
        return ""


class TestLLMManager(unittest.TestCase):
    def test_falls_back_to_working_provider(self):
        echo = EchoProvider()
        manager = LLMManager(providers=[FailingProvider(), echo])
        result = manager.generate([{"role": "user", "content": "hello"}])
        self.assertEqual(result, "echo: hello")
        self.assertEqual(manager.last_provider, "echo")

    def test_raises_when_all_fail(self):
        manager = LLMManager(providers=[FailingProvider(), EmptyProvider()])
        with self.assertRaises(ProviderError):
            manager.generate([{"role": "user", "content": "hello"}])

    def test_requires_messages(self):
        manager = LLMManager(providers=[EchoProvider()])
        with self.assertRaises(ProviderError):
            manager.generate([])

    def test_params_forwarded(self):
        echo = EchoProvider()
        manager = LLMManager(providers=[echo])
        manager.generate([{"role": "user", "content": "hi"}], max_tokens=42, temperature=0.3)
        self.assertEqual(echo.last_params["max_tokens"], 42)
        self.assertEqual(echo.last_params["temperature"], 0.3)

    def test_chat_wrapper_builds_system_message(self):
        echo = EchoProvider()
        manager = LLMManager(providers=[echo])
        manager.chat("ping", system="be nice")
        self.assertEqual(echo.last_messages[0], {"role": "system", "content": "be nice"})

    def test_status_lists_providers(self):
        manager = LLMManager(providers=[EchoProvider()])
        status = manager.status()
        self.assertIn("providers", status)
        self.assertEqual(status["providers"][0]["name"], "echo")


class TestLocalProvider(unittest.TestCase):
    def test_unavailable_without_model_path(self):
        provider = LocalTransformersProvider(model_path="")
        self.assertFalse(provider.available())

    def test_describe_shape(self):
        provider = LocalTransformersProvider(model_path="")
        info = provider.describe()
        self.assertEqual(info["name"], "local")
        self.assertIn("available", info)


class TestRequestChatCompletion(unittest.TestCase):
    def test_returns_none_without_messages(self):
        self.assertIsNone(request_chat_completion({"messages": []}))


class TestOobaboogaModelPassthrough(unittest.TestCase):
    def test_model_forwarded_in_payload(self):
        try:
            import requests  # noqa: F401
        except Exception:
            self.skipTest("requests unavailable")
        from unittest import mock

        from utils.llm_provider import OobaboogaProvider

        provider = OobaboogaProvider(host="127.0.0.1:1")
        with mock.patch("requests.post") as post:
            post.return_value.status_code = 200
            post.return_value.json.return_value = {"choices": [{"message": {"content": "hi"}}]}
            out = provider.generate([{"role": "user", "content": "x"}], model="beta")
        self.assertEqual(out, "hi")
        _, kwargs = post.call_args
        self.assertEqual(kwargs["json"]["model"], "beta")


if __name__ == "__main__":
    unittest.main()
