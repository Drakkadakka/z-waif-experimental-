"""Tests for the translation engine."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_translate_"))

from utils.translator import (
    CODE_TO_NAME,
    TranslationEngine,
    guess_script_language,
    normalize_language,
)


class TestLanguageHelpers(unittest.TestCase):
    def test_name_to_code(self):
        self.assertEqual(normalize_language("Japanese"), "ja")
        self.assertEqual(normalize_language("spanish"), "es")

    def test_code_passthrough(self):
        self.assertEqual(normalize_language("fr"), "fr")
        self.assertEqual(normalize_language("pt-BR"), "pt")

    def test_unknown(self):
        self.assertIsNone(normalize_language("klingon"))
        self.assertIsNone(normalize_language(""))

    def test_script_guesses(self):
        self.assertEqual(guess_script_language("こんにちは"), "ja")
        self.assertEqual(guess_script_language("안녕하세요"), "ko")
        self.assertEqual(guess_script_language("你好世界"), "zh")
        self.assertEqual(guess_script_language("Привет"), "ru")
        self.assertEqual(guess_script_language("hello there"), "en")


class TestTranslationEngine(unittest.TestCase):
    def _engine(self):
        # Injected translator: uppercase + target suffix; deterministic for tests.
        return TranslationEngine(translate_fn=lambda text, target, source: "{0}|{1}".format(text, target))

    def test_translate_uses_injected_provider(self):
        result = self._engine().translate("hello", "es", "en")
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "hello|es")
        self.assertEqual(result.provider, "injected")

    def test_identity_when_same_language(self):
        result = self._engine().translate("hello", "en", "en")
        self.assertTrue(result.ok)
        self.assertEqual(result.text, "hello")
        self.assertEqual(result.provider, "identity")

    def test_translate_to_helper(self):
        self.assertEqual(self._engine().translate_to("hi", "fr"), "hi|fr")

    def test_detect_language_returns_string(self):
        self.assertIsInstance(self._engine().detect_language("hello world"), str)

    def test_status(self):
        status = self._engine().status()
        self.assertIn("providers", status)


class TestCommands(unittest.TestCase):
    def setUp(self):
        self.engine = TranslationEngine(translate_fn=lambda text, target, source: "{0}->{1}".format(text, target))

    def test_translate_x_to_y(self):
        reply = self.engine.handle_text_command("translate hello there to Spanish")
        self.assertIsNotNone(reply)
        self.assertIn("->es", reply)

    def test_say_x_in_y(self):
        reply = self.engine.handle_text_command("say good morning in French")
        self.assertIsNotNone(reply)
        self.assertIn("->fr", reply)

    def test_translate_to_colon(self):
        reply = self.engine.handle_text_command("translate to German: good night")
        self.assertIsNotNone(reply)
        self.assertIn("->de", reply)

    def test_non_command(self):
        self.assertIsNone(self.engine.handle_text_command("just chatting normally"))


if __name__ == "__main__":
    unittest.main()
