"""Tests for the Minecraft chat handler (loop guard, commands, replies)."""

import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_mc_"))

from utils.minecraft_handler import MinecraftHandler


class TestMinecraftHandler(unittest.TestCase):
    def setUp(self):
        # Avoid reading real Configurables; env provides the username/follow.
        self.handler = MinecraftHandler()
        self.handler.username = "WaifuBot"
        self.handler.bot_names = ["WaifuBot"]
        self.handler.follow_target = "Steve"

    def test_parse_command(self):
        self.assertEqual(self.handler.parse_command("hey #follow come here"), "follow come here")
        self.assertEqual(self.handler.parse_command("/drop stuff"), "drop stuff")
        self.assertIsNone(self.handler.parse_command("just talking"))

    def test_translate_command(self):
        self.assertEqual(self.handler.translate_command("follow"), "#follow player Steve")
        self.assertEqual(self.handler.translate_command("drop"), ".drop")
        self.assertEqual(self.handler.translate_command("say hi"), "say hi")

    def test_bot_message_loop_guard(self):
        self.assertTrue(self.handler.is_bot_message("WaifuBot", "hello"))
        self.assertTrue(self.handler.is_bot_message("", "WaifuBot: hello"))
        self.assertFalse(self.handler.is_bot_message("Alex", "hello"))

    def test_process_ignores_own_message(self):
        import asyncio

        result = asyncio.run(
            self.handler.process({"author": "WaifuBot", "message": "hi"})
        )
        self.assertEqual(result["action"], "ignored")
        self.assertEqual(result["status"], "success")

    def test_process_runs_command(self):
        import asyncio

        with mock.patch("utils.minecraft.send_chat", return_value=True) as send:
            result = asyncio.run(
                self.handler.process({"author": "Alex", "message": "#follow me"})
            )
        self.assertEqual(result["action"], "command")
        self.assertTrue(result["sent"])
        send.assert_called_once()

    def test_process_replies(self):
        import asyncio

        async def fake_reply(_message):
            return "hi Alex"

        with mock.patch.object(self.handler, "generate_reply", fake_reply), \
             mock.patch("utils.minecraft.send_chat", return_value=True):
            result = asyncio.run(
                self.handler.process({"author": "Alex", "message": "how are you?"})
            )
        self.assertEqual(result["action"], "reply")
        self.assertEqual(result["reply"], "hi Alex")


if __name__ == "__main__":
    unittest.main()
