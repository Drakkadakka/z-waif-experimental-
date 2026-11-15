"""Example translation provider.

Run:  python examples/plugins/example_translation_provider.py

A toy "leet" translator registered ahead of the built-in providers.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.translator import BaseTranslator, TranslationEngine, get_translation_engine

_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}


class LeetTranslator(BaseTranslator):
    name = "leet"

    def available(self) -> bool:
        return True

    def can_pair(self, source: str, target: str) -> bool:
        return target == "leet"

    def translate(self, text: str, target: str, source: str = "auto") -> str:
        return "".join(_LEET.get(ch.lower(), ch) for ch in text)


def main() -> None:
    engine = get_translation_engine()
    engine.providers.insert(0, LeetTranslator())
    result = engine.translate("hello world", "leet", "en")
    print("Translated:", result.text, "(via", result.provider + ")")
    # Also works through the engine directly:
    print("Helper:", TranslationEngine(providers=[LeetTranslator()]).translate_to("cool", "leet"))


if __name__ == "__main__":
    main()
