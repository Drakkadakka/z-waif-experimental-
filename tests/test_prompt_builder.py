"""Tests for the prompt builder."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_prompt_"))

from utils.persistence import JsonStore
from utils.prompt_builder import (
    PromptBuilder,
    PromptSection,
    PromptTemplate,
    estimate_tokens,
    render,
)


def _builder():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_prompt_"), "p.json"))
    return PromptBuilder(store)


class TestRender(unittest.TestCase):
    def test_replaces_known_vars(self):
        self.assertEqual(render("hi {name}", {"name": "alice"}), "hi alice")

    def test_leaves_unknown_braces(self):
        self.assertEqual(render("a {unknown} b", {}), "a {unknown} b")

    def test_roleplay_braces_survive(self):
        self.assertEqual(render("{a} *looks* {b}", {"a": "x"}), "x *looks* {b}")

    def test_estimate_tokens(self):
        self.assertGreater(estimate_tokens("a" * 40), 0)
        self.assertEqual(estimate_tokens(""), 0)


class TestBuild(unittest.TestCase):
    def test_default_templates_present(self):
        template_ids = [t.id for t in _builder().templates()]
        self.assertIn("chat", template_ids)
        self.assertIn("concise", template_ids)

    def test_sections_in_order(self):
        builder = _builder()
        built = builder.build("concise", {"persona": "You are a bot.", "message": "hi"})
        self.assertLess(built.text.index("You are a bot."), built.text.index("hi"))
        self.assertEqual(built.included, ["persona", "user"])

    def test_missing_variables_dropped(self):
        built = _builder().build("chat", {"persona": "Only persona here.", "message": "hi"})
        self.assertIn("persona", built.included)
        self.assertNotIn("history", built.included)

    def test_token_budget_drops_low_priority(self):
        builder = _builder()
        long_history = "x " * 500
        built = builder.build("chat", {
            "persona": "short",
            "message": "hi",
            "profile": "profile",
            "history": long_history,
        }, token_budget=60)
        self.assertIn("history", built.dropped)
        self.assertIn("user", built.included)

    def test_register_and_persist_template(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_prompt_"), "p.json"))
        builder = PromptBuilder(store)
        builder.register_template(PromptTemplate(
            id="custom", name="Custom",
            sections=[PromptSection("persona", "{persona}", priority=90)],
        ))
        reopened = PromptBuilder(store)
        self.assertIsNotNone(reopened.get_template("custom"))

    def test_status(self):
        status = _builder().status()
        self.assertTrue(any(t["id"] == "chat" for t in status["templates"]))


if __name__ == "__main__":
    unittest.main()
