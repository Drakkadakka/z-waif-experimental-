"""A small synchronous WebSocket client that works with either library.

The VTuber/OBS/VNyan backends need a *blocking* WebSocket client. Rather than
hard-depending on ``websocket-client``, this module offers a single
:func:`open_websocket` factory and :class:`SyncWebSocket` wrapper that use
``websocket-client`` when available and otherwise drive the already-required
``websockets`` (async) library from a dedicated background event loop.

That means the avatar backends work with just ``websockets`` installed, and
still prefer ``websocket-client`` when the user has it.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Optional

try:  # preferred: simple blocking client
    import websocket as _wsclient  # type: ignore
except Exception:  # pragma: no cover
    _wsclient = None  # type: ignore

try:  # fallback: async library (already a project dependency)
    import websockets as _websockets  # type: ignore
except Exception:  # pragma: no cover
    _websockets = None  # type: ignore


def available_backend() -> Optional[str]:
    """Return the name of the available WebSocket backend, or ``None``."""

    if _wsclient is not None:
        return "websocket-client"
    if _websockets is not None:
        return "websockets"
    return None


def is_available() -> bool:
    return available_backend() is not None


class _LoopThread:
    """A shared background asyncio loop used by the websockets fallback."""

    _instance: Optional["_LoopThread"] = None

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="zw-ws-loop", daemon=True)

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self._ready.set()
        self.loop.run_forever()

    @classmethod
    def get(cls) -> "_LoopThread":
        if cls._instance is None:
            instance = cls()
            instance.thread.start()
            instance._ready.wait(5)
            cls._instance = instance
        return cls._instance


class SyncWebSocket:
    """Blocking WebSocket facade over ``websocket-client`` or ``websockets``."""

    def __init__(self) -> None:
        self._conn = None
        self._backend: Optional[str] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @property
    def backend(self) -> Optional[str]:
        return self._backend

    def connect(self, url: str, timeout: float = 5.0) -> None:
        backend = available_backend()
        if backend is None:
            raise RuntimeError("no WebSocket library available (install websocket-client or websockets)")

        if backend == "websocket-client":
            self._conn = _wsclient.create_connection(url, timeout=timeout)
            self._backend = backend
            return

        loop = _LoopThread.get().loop
        future = asyncio.run_coroutine_threadsafe(
            _websockets.connect(url, open_timeout=timeout, max_size=None, ping_interval=None), loop
        )
        self._conn = future.result(timeout + 5)
        self._loop = loop
        self._backend = backend

    def send(self, message: str) -> None:
        if self._backend == "websocket-client":
            self._conn.send(message)
            return
        future = asyncio.run_coroutine_threadsafe(self._conn.send(message), self._loop)
        future.result(10)

    def _recv_async(self):
        return self._conn.recv()

    def recv(self, timeout: float = 5.0) -> str:
        if self._backend == "websocket-client":
            try:
                self._conn.settimeout(timeout)
            except Exception:
                pass
            return self._conn.recv()
        future = asyncio.run_coroutine_threadsafe(self._recv_async(), self._loop)
        return future.result(timeout + 1)

    def close(self) -> None:
        try:
            if self._backend == "websocket-client":
                self._conn.close()
            elif self._conn is not None and self._loop is not None:
                future = asyncio.run_coroutine_threadsafe(self._conn.close(), self._loop)
                future.result(5)
        except Exception:
            pass
        finally:
            self._conn = None
            self._backend = None


def open_websocket(url: str, timeout: float = 5.0) -> SyncWebSocket:
    """Open a blocking WebSocket connection to ``url``."""

    client = SyncWebSocket()
    client.connect(url, timeout=timeout)
    return client
