"""Tests for the multi-model conversation mixer (and the original mixer)."""

import asyncio
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_mixer_"))

from utils.conversation_mixer import (
    ConversationMixer,
    ModelResponse,
    ModelSpec,
    MultiModelMixer,
)


class TestOriginalMixer(unittest.TestCase):
    def test_still_works(self):
        mixer = ConversationMixer({"a": 1.0})
        responses = {"a": ModelResponse("hello", 1.0, "happy", 1.0)}
        self.assertEqual(asyncio.run(mixer.mix_responses(responses)), "hello")


class TestModelSpec(unittest.TestCase):
    def test_from_dict(self):
        spec = ModelSpec.from_dict({"name": "alpha", "endpoint": "http://x", "model": "m", "weight": 2})
        self.assertEqual(spec.name, "alpha")
        self.assertEqual(spec.endpoint, "http://x")
        self.assertEqual(spec.weight, 2.0)


def _gen_factory(mapping):
    def _gen(spec, messages):
        value = mapping[spec.name]
        if isinstance(value, Exception):
            raise value
        return value
    return _gen


class TestMultiModelMixer(unittest.TestCase):
    def test_best_strategy_prefers_relevant_weighted(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha", weight=1.0), ModelSpec("beta", weight=0.4)],
            strategy="best",
            generate_fn=_gen_factory({"alpha": "hello my friend", "beta": "completely unrelated nonsense"}),
        )
        result = mixer.mix([{"role": "user", "content": "hello friend"}])
        self.assertEqual(result.winner, "alpha")
        self.assertEqual(result.primary, "hello my friend")

    def test_ensemble_returns_alternates(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha", weight=1.0), ModelSpec("beta", weight=0.5)],
            strategy="ensemble",
            generate_fn=_gen_factory({"alpha": "hello friend", "beta": "hi there friend"}),
        )
        result = mixer.mix([{"role": "user", "content": "hello friend"}])
        self.assertTrue(result.alternates)
        self.assertNotIn(result.winner, [c.name for c in result.alternates])

    def test_blend_merges_close_short_replies(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha", weight=1.0), ModelSpec("beta", weight=1.0)],
            strategy="blend",
            generate_fn=_gen_factory({"alpha": "hi one", "beta": "hi two"}),
        )
        result = mixer.mix([{"role": "user", "content": "hi"}])
        self.assertIn("hi one", result.primary)
        self.assertIn("hi two", result.primary)

    def test_errors_are_captured(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha"), ModelSpec("beta")],
            strategy="best",
            generate_fn=_gen_factory({"alpha": "ok reply", "beta": RuntimeError("boom")}),
        )
        result = mixer.mix([{"role": "user", "content": "hi"}])
        self.assertEqual(result.winner, "alpha")
        errors = [c for c in result.contributions if c.error]
        self.assertEqual(len(errors), 1)
        self.assertIn("boom", errors[0].error)

    def test_all_fail_returns_empty_primary(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha")],
            generate_fn=_gen_factory({"alpha": RuntimeError("x")}),
        )
        result = mixer.mix([{"role": "user", "content": "hi"}])
        self.assertEqual(result.primary, "")

    def test_respond_shape(self):
        mixer = MultiModelMixer(
            [ModelSpec("alpha"), ModelSpec("beta")],
            strategy="ensemble",
            generate_fn=_gen_factory({"alpha": "a", "beta": "b"}),
        )
        payload = mixer.respond([{"role": "user", "content": "hi"}])
        self.assertIn("primary", payload)
        self.assertIn("alternates", payload)

    def test_parallel_workers(self):
        mixer = MultiModelMixer(
            [ModelSpec("a"), ModelSpec("b"), ModelSpec("c")],
            generate_fn=_gen_factory({"a": "1", "b": "2", "c": "3"}),
            max_workers=3,
        )
        result = mixer.mix([{"role": "user", "content": "hi"}])
        self.assertEqual(len(result.contributions), 3)


if __name__ == "__main__":
    unittest.main()
