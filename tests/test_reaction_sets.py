"""Tests for custom reaction sets."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_reactions_"))

from utils.persistence import JsonStore
from utils.reaction_sets import (
    REACTION_AVATAR,
    REACTION_HOME,
    REACTION_TEXT,
    Reaction,
    ReactionManager,
    ReactionRule,
    ReactionSet,
)


def _manager():
    store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_react_"), "r.json"))
    return ReactionManager(store)


class TestResolve(unittest.TestCase):
    def test_default_set_present(self):
        self.assertIn("expressive", _manager().sets)

    def test_happy_fires_reactions(self):
        fired = _manager().resolve("happy", text="yay", source="assistant", intensity=0.8)
        types = {item.reaction.type for item in fired}
        self.assertIn(REACTION_AVATAR, types)
        self.assertIn(REACTION_TEXT, types)

    def test_no_match(self):
        self.assertEqual(_manager().resolve("confused"), [])

    def test_cooldown(self):
        manager = _manager()
        first = manager.resolve("happy")
        self.assertTrue(first)
        second = manager.resolve("happy")
        self.assertEqual(second, [])

    def test_keyword_rule(self):
        manager = _manager()
        manager.add_set(ReactionSet(
            id="custom", name="Custom",
            rules=[ReactionRule(id="song", keywords=["lofi"], reactions=[Reaction(REACTION_TEXT, "🎵")])],
        ), persist=False)
        fired = manager.resolve("neutral", text="put on some lofi", set_ids=["custom"])
        self.assertEqual(len(fired), 1)

    def test_disabled_rule_not_fired(self):
        manager = _manager()
        manager.add_set(ReactionSet(
            id="off", name="Off",
            rules=[ReactionRule(id="r", emotions=["happy"], reactions=[Reaction(REACTION_TEXT, "x")], enabled=False)],
        ), persist=False)
        self.assertEqual(manager.resolve("happy", set_ids=["off"]), [])

    def test_min_intensity(self):
        manager = _manager()
        manager.add_set(ReactionSet(
            id="intense", name="Intense",
            rules=[ReactionRule(id="r", emotions=["happy"], reactions=[Reaction(REACTION_TEXT, "x")], min_intensity=0.8)],
        ), persist=False)
        self.assertEqual(manager.resolve("happy", intensity=0.2, set_ids=["intense"]), [])
        self.assertEqual(len(manager.resolve("happy", intensity=0.9, set_ids=["intense"])), 1)


class TestDispatchAndPersistence(unittest.TestCase):
    def test_dispatch_calls_handler(self):
        manager = _manager()
        seen = []
        manager.register_handler(REACTION_AVATAR, lambda value, fired: seen.append(value))
        manager.dispatch(manager.resolve("happy"))
        self.assertTrue(seen)

    def test_rule_roundtrip(self):
        rule = ReactionRule.from_dict({
            "id": "r", "emotions": ["happy"], "reactions": [{"type": "text", "value": "hi"}],
        })
        self.assertEqual(rule.to_dict()["emotions"], ["happy"])

    def test_custom_set_persists(self):
        store = JsonStore(os.path.join(tempfile.mkdtemp(prefix="zwaif_react_"), "r.json"))
        manager = ReactionManager(store)
        manager.add_set(ReactionSet(id="mine", name="Mine", rules=[]))
        reopened = ReactionManager(store)
        self.assertIn("mine", reopened.sets)

    def test_status(self):
        status = _manager().status()
        self.assertTrue(any(s["id"] == "expressive" for s in status["sets"]))


if __name__ == "__main__":
    unittest.main()
