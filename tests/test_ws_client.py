"""Tests for the dual-backend synchronous WebSocket helper."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_ws_"))

from utils.ws_client import SyncWebSocket, available_backend, is_available, open_websocket


class TestBackend(unittest.TestCase):
    def test_available_backend_is_known(self):
        backend = available_backend()
        self.assertIn(backend, (None, "websocket-client", "websockets"))

    def test_is_available_matches(self):
        self.assertEqual(is_available(), available_backend() is not None)

    def test_fresh_client_has_no_backend(self):
        self.assertIsNone(SyncWebSocket().backend)


class TestConnection(unittest.TestCase):
    def test_connect_failure_is_reported(self):
        """Connecting to a closed port should raise (or no backend at all)."""

        if not is_available():
            with self.assertRaises(RuntimeError):
                open_websocket("ws://127.0.0.1:1/", timeout=1)
            return
        # Port 1 is almost always closed -> expect any connection error.
        with self.assertRaises(Exception):
            open_websocket("ws://127.0.0.1:1/", timeout=1)

    def test_close_is_safe_without_connection(self):
        SyncWebSocket().close()  # should not raise


if __name__ == "__main__":
    unittest.main()
