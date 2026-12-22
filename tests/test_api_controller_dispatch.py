"""Tests for the API controller's cross-backend dispatch and fallback.

Everything routed through the controller should still produce a response when
the configured backend is unavailable but another one (e.g. a locally loaded
model) is, and should say so clearly when nothing is loaded at all.
"""

import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_ctrl_"))
os.environ.setdefault("ZW_API_RETRY_ATTEMPTS", "1")


def _controller():
    try:
        import API.api_controller as controller
    except Exception as exc:  # heavy optional deps unavailable
        return None
    # Keep tests fast and deterministic: no retry sleeps.
    controller.API_RETRY_ATTEMPTS = 1
    return controller


class TestDispatchStandard(unittest.TestCase):
    def setUp(self):
        self.controller = _controller()
        if self.controller is None:
            self.skipTest("api_controller unavailable")

    def test_falls_back_to_connected_backend(self):
        controller = self.controller
        with mock.patch.object(controller, "API_TYPE", "Oobabooga"), \
             mock.patch.object(controller, "is_api_type_connected", lambda t: t == "Local"), \
             mock.patch.object(controller, "_standard_for",
                               lambda t, *a, **k: "Error: down" if t == "Oobabooga" else "hello there"):
            out = controller.dispatch_standard([{"role": "user", "content": "hi"}], 0, [], 32, "card", "preset")
        self.assertEqual(out, "hello there")

    def test_reports_no_model_loaded(self):
        controller = self.controller
        with mock.patch.object(controller, "API_TYPE", "Oobabooga"), \
             mock.patch.object(controller, "is_api_type_connected", lambda t: False), \
             mock.patch.object(controller, "_standard_for", lambda t, *a, **k: "Error: down"), \
             mock.patch("utils.model_manager.loaded_models", lambda: []):
            out = controller.dispatch_standard([{"role": "user", "content": "hi"}], 0, [], 32, "card", "preset")
        self.assertIn("no AI model is loaded", out)


class TestDispatchStream(unittest.TestCase):
    def setUp(self):
        self.controller = _controller()
        if self.controller is None:
            self.skipTest("api_controller unavailable")

    def test_stream_falls_back(self):
        controller = self.controller
        with mock.patch.object(controller, "API_TYPE", "Oobabooga"), \
             mock.patch.object(controller, "is_api_type_connected", lambda t: t == "Local"), \
             mock.patch.object(controller, "_stream_for",
                               lambda t, *a, **k: iter([]) if t == "Oobabooga" else iter([{"message": {"content": "hi"}}])):
            chunks = list(controller.dispatch_stream([{"role": "user", "content": "hi"}], 0, [], 32, "card", "preset"))
        self.assertEqual(chunks, ["hi"])


if __name__ == "__main__":
    unittest.main()
