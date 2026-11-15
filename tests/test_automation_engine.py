"""Tests for the automation rules engine."""

import os
import tempfile
import unittest
from datetime import datetime

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_auto_"))

from utils.automation_engine import (
    AutomationContext,
    AutomationEngine,
    Rule,
    Trigger,
    _in_time_window,
)


class TestTimeWindow(unittest.TestCase):
    def test_simple_window(self):
        self.assertTrue(_in_time_window(10, (9, 17)))
        self.assertFalse(_in_time_window(18, (9, 17)))

    def test_wrap_around(self):
        self.assertTrue(_in_time_window(23, (22, 6)))
        self.assertTrue(_in_time_window(3, (22, 6)))
        self.assertFalse(_in_time_window(12, (22, 6)))

    def test_none_window_always_true(self):
        self.assertTrue(_in_time_window(0, None))


class TestTrigger(unittest.TestCase):
    def test_emotion_match(self):
        trigger = Trigger(emotions=["joy", "happy"])
        self.assertTrue(trigger.matches(AutomationContext(emotion="JOY")))
        self.assertFalse(trigger.matches(AutomationContext(emotion="sad")))

    def test_keyword_match(self):
        trigger = Trigger(keywords=["lofi"])
        self.assertTrue(trigger.matches(AutomationContext(text="put on some lofi beats")))
        self.assertFalse(trigger.matches(AutomationContext(text="classical music")))

    def test_source_filter(self):
        trigger = Trigger(sources=["discord"])
        self.assertTrue(trigger.matches(AutomationContext(source="discord")))
        self.assertFalse(trigger.matches(AutomationContext(source="twitch")))

    def test_min_intensity(self):
        trigger = Trigger(min_intensity=0.5)
        self.assertFalse(trigger.matches(AutomationContext(intensity=0.2)))
        self.assertTrue(trigger.matches(AutomationContext(intensity=0.9)))

    def test_weekday_filter(self):
        monday = datetime(2026, 1, 5, 12, 0)  # a Monday
        trigger = Trigger(weekdays=[0])
        self.assertTrue(trigger.matches(AutomationContext(timestamp=monday)))
        trigger_other = Trigger(weekdays=[2])
        self.assertFalse(trigger_other.matches(AutomationContext(timestamp=monday)))

    def test_from_dict(self):
        trigger = Trigger.from_dict({"emotions": ["joy"], "time_window": [22, 6], "min_intensity": 0.3})
        self.assertEqual(trigger.emotions, ["joy"])
        self.assertEqual(trigger.time_window, (22, 6))
        self.assertAlmostEqual(trigger.min_intensity, 0.3)


class TestRule(unittest.TestCase):
    def test_roundtrip(self):
        rule = Rule.from_dict({
            "id": "r1",
            "actions": [{"provider": "hue", "action": "on"}],
            "trigger": {"emotions": ["joy"]},
            "priority": 5,
            "cooldown_seconds": 10,
        })
        self.assertEqual(rule.id, "r1")
        self.assertEqual(rule.priority, 5)
        data = rule.to_dict()
        self.assertEqual(data["trigger"]["emotions"], ["joy"])

    def test_cooldown(self):
        rule = Rule(id="r", cooldown_seconds=100)
        self.assertTrue(rule.is_ready())
        rule.mark_fired()
        self.assertFalse(rule.is_ready())

    def test_once_per_session(self):
        rule = Rule(id="r", once_per_session=True)
        self.assertTrue(rule.is_ready())
        rule.mark_fired()
        self.assertFalse(rule.is_ready())

    def test_disabled_rule_not_ready(self):
        rule = Rule(id="r", enabled=False)
        self.assertFalse(rule.is_ready())


class TestAutomationEngine(unittest.TestCase):
    def setUp(self):
        self.engine = AutomationEngine()

    def test_priority_ordering(self):
        self.engine.add_rule(Rule(id="low", actions=[{"a": 1}], trigger=Trigger(emotions=["joy"]), priority=1))
        self.engine.add_rule(Rule(id="high", actions=[{"a": 2}], trigger=Trigger(emotions=["joy"]), priority=10))
        fired = self.engine.evaluate(AutomationContext(emotion="joy"))
        self.assertEqual([f.rule.id for f in fired], ["high", "low"])

    def test_cooldown_prevents_refire(self):
        self.engine.add_rule(Rule(id="r", actions=[{}], trigger=Trigger(emotions=["joy"]), cooldown_seconds=100))
        self.assertEqual(len(self.engine.evaluate(AutomationContext(emotion="joy"))), 1)
        self.assertEqual(len(self.engine.evaluate(AutomationContext(emotion="joy"))), 0)

    def test_no_match(self):
        self.engine.add_rule(Rule(id="r", actions=[{}], trigger=Trigger(emotions=["joy"])))
        self.assertEqual(self.engine.evaluate(AutomationContext(emotion="sad")), [])

    def test_remove_and_toggle(self):
        self.engine.add_rule(Rule(id="r", actions=[{}], trigger=Trigger(emotions=["joy"])))
        self.assertTrue(self.engine.set_enabled("r", False))
        self.assertEqual(self.engine.evaluate(AutomationContext(emotion="joy")), [])
        self.assertTrue(self.engine.remove_rule("r"))
        self.assertFalse(self.engine.remove_rule("r"))

    def test_load_rules_skips_bad_entries(self):
        self.engine.load_rules([{"id": "ok", "trigger": {}}, {"no_id": True}])
        self.assertEqual([r.id for r in self.engine.rules()], ["ok"])

    def test_reset_cooldowns(self):
        self.engine.add_rule(Rule(id="r", actions=[{}], trigger=Trigger(emotions=["joy"]), cooldown_seconds=100))
        self.engine.evaluate(AutomationContext(emotion="joy"))
        self.engine.reset_cooldowns()
        self.assertEqual(len(self.engine.evaluate(AutomationContext(emotion="joy"))), 1)


if __name__ == "__main__":
    unittest.main()
