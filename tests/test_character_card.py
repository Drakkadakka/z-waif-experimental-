"""Tests for the character card loader/manager."""

import json
import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_card_"))

from utils.character_card import (
    CharacterCard,
    active_card_name,
    find_card_path,
    list_cards,
    load_card_from_text,
    save_card_from_text,
    set_active_card,
)


class TestParsing(unittest.TestCase):
    def test_flat_dict(self):
        card = CharacterCard.from_dict({"name": "Aria", "personality": "cheerful and playful"})
        self.assertEqual(card.name, "Aria")
        self.assertIn("playful", card.personality)

    def test_v2_nested(self):
        card = CharacterCard.from_dict({"data": {"name": "Bolt", "description": "an energetic spark"}})
        self.assertEqual(card.name, "Bolt")
        self.assertIn("energetic", card.description)

    def test_tone_profile(self):
        card = CharacterCard.from_dict({"description": "warm and caring and kind"})
        tone = card.tone_profile()
        self.assertGreater(tone["warm"], 0)

    def test_persona_block(self):
        card = CharacterCard.from_dict({"name": "X", "personality": "shy"})
        self.assertIn("Name: X", card.persona_block())
        self.assertIn("shy", card.persona_block())


class TestLoadFromText(unittest.TestCase):
    def test_json_text(self):
        card = load_card_from_text(json.dumps({"name": "Nova", "personality": "confident"}))
        self.assertEqual(card.name, "Nova")

    def test_invalid_text(self):
        self.assertIsNone(load_card_from_text("not a card"))


class TestStorageAndActivation(unittest.TestCase):
    def test_save_paste_and_activate(self):
        text = json.dumps({"name": "Saved", "personality": "witty and sarcastic"})
        path = save_card_from_text("Saved", text)
        self.assertTrue(os.path.isfile(path))
        self.assertIn("Saved", list_cards())

        card = set_active_card("Saved")
        self.assertIsNotNone(card)
        self.assertEqual(card.name, "Saved")
        self.assertEqual(active_card_name(), "Saved")
        self.assertEqual(os.environ.get("CHARACTER_CARD"), "Saved")

    def test_find_card_path(self):
        directory = tempfile.mkdtemp(prefix="zwaif_cards_")
        path = os.path.join(directory, "Direct.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"name": "Direct"}))
        self.assertEqual(find_card_path(path), path)

    def test_set_unknown_card(self):
        self.assertIsNone(set_active_card("does-not-exist-xyz"))


if __name__ == "__main__":
    unittest.main()
