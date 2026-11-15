"""Thread-safe, crash-safe JSON persistence used across Z-Waif.

This module is intentionally dependency free (standard library only) so that
it can be imported from every worker thread in the application (Twitch,
Discord, Gradio, the alarm loop, RVC, ...) without pulling in torch/gradio.

Two guarantees are provided:

* **Atomic writes** - data is written to a temporary file, flushed, ``fsync``ed
  and then :func:`os.replace`d over the real file. A crash mid-write can never
  leave a half written / corrupt JSON document behind.
* **Thread safety** - every read/modify/write cycle is guarded by a re-entrant
  lock, so concurrent callers cannot clobber each other's updates.

The public surface is a single class, :class:`JsonStore`, plus a couple of
helpers (:func:`ensure_dir`, :func:`default_data_dir`).
"""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Dict, Iterator, List, Optional, TypeVar

T = TypeVar("T")

#: Directory used when ``ZWAIF_DATA_DIR`` is not set. Resolves to ``<repo>/data``.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_DIR = os.path.join(_REPO_ROOT, "data")


def default_data_dir() -> str:
    """Return the directory where runtime state (profiles, analytics, ...) lives.

    Overridable through the ``ZWAIF_DATA_DIR`` environment variable so tests and
    portable installs can redirect all persisted state to another location.
    """

    return os.environ.get("ZWAIF_DATA_DIR", DEFAULT_DATA_DIR)


def ensure_dir(path: str) -> str:
    """Create ``path`` (and parents) if needed and return it."""

    if path:
        os.makedirs(path, exist_ok=True)
    return path


def resolve_data_path(*parts: str) -> str:
    """Join ``parts`` onto the configured data directory and ensure the parent exists.

    The final component is treated as a file name, so only the containing
    directory is created. For example ``resolve_data_path("a", "b.json")``
    creates ``<data>/a`` and returns ``<data>/a/b.json``.
    """

    base = ensure_dir(default_data_dir())
    path = os.path.join(base, *parts)
    parent = os.path.dirname(path)
    if parent:
        ensure_dir(parent)
    return path


def _json_default(value: Any) -> Any:
    """Fallback encoder so ``set``/``datetime``/etc. can be persisted safely."""

    if isinstance(value, (set, frozenset)):
        return sorted(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    try:
        return str(value)
    except Exception:  # pragma: no cover - defensive
        return None


class JsonStore:
    """A tiny, atomic, thread-safe key/value store backed by a JSON document.

    The store keeps a full in-memory copy of the document and writes the whole
    thing back on mutation. This is fine for the sizes involved here (thousands
    of small records) and keeps the implementation simple and robust.
    """

    def __init__(
        self,
        path: str,
        default_factory: Callable[[], T] = dict,  # type: ignore[assignment]
        indent: int = 2,
        autosave: bool = True,
    ) -> None:
        self.path = os.path.abspath(path)
        self._default_factory = default_factory
        self._indent = indent
        self._autosave = autosave
        self._lock = threading.RLock()
        self._dirty = False

        ensure_dir(os.path.dirname(self.path) or ".")
        self._data: Any = self._read_from_disk()

    # ------------------------------------------------------------------
    # Internal disk helpers
    # ------------------------------------------------------------------
    def _read_from_disk(self) -> Any:
        if not os.path.exists(self.path):
            return self._default_factory()

        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except (json.JSONDecodeError, OSError, ValueError):
            # Preserve the damaged file for forensic purposes instead of nuking it.
            backup = "{0}.corrupt.{1}".format(self.path, int(time.time()))
            try:
                os.replace(self.path, backup)
            except OSError:
                pass
            return self._default_factory()

    def _write_to_disk(self, data: Any) -> None:
        ensure_dir(os.path.dirname(self.path) or ".")
        tmp_path = "{0}.{1}.{2}.tmp".format(
            self.path, os.getpid(), threading.get_ident()
        )
        try:
            with open(tmp_path, "w", encoding="utf-8") as handle:
                json.dump(
                    data,
                    handle,
                    indent=self._indent,
                    ensure_ascii=False,
                    default=_json_default,
                )
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @property
    def lock(self) -> threading.RLock:
        """Expose the lock so callers can build compound atomic operations."""

        return self._lock

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        """Yield the *live* mutable document, persisting on clean exit.

        Usage::

            with store.transaction() as data:
                data["counter"] = data.get("counter", 0) + 1
        """

        with self._lock:
            # Snapshot the document so a failed transaction rolls the *in-memory*
            # view back too, keeping it consistent with what is on disk.
            snapshot = json.loads(json.dumps(self._data, default=_json_default))
            try:
                yield self._data
            except Exception:
                # Discard partial mutations from memory and leave disk untouched.
                self._data = snapshot
                raise
            else:
                self._dirty = True
                if self._autosave:
                    self._write_to_disk(self._data)

    def reload(self) -> Any:
        """Re-read the document from disk (drops unsaved in-memory state)."""

        with self._lock:
            self._data = self._read_from_disk()
            self._dirty = False
            return self.data

    def save(self) -> None:
        """Persist the current in-memory document to disk."""

        with self._lock:
            self._write_to_disk(self._data)
            self._dirty = False

    @property
    def data(self) -> Any:
        """Return a deep-ish copy of the document for safe external reading."""

        with self._lock:
            return json.loads(json.dumps(self._data, default=_json_default))

    def mutate(self, mutator: Callable[[Any], Optional[T]]) -> Optional[T]:
        """Run ``mutator`` against the live document inside a transaction.

        Returns whatever ``mutator`` returns, so callers can both mutate and
        read a derived value atomically::

            new_id = store.mutate(lambda d: d.setdefault("items", []).append(x))
        """

        with self._lock:
            result = mutator(self._data)
            self._dirty = True
            if self._autosave:
                self._write_to_disk(self._data)
            return result

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            if isinstance(self._data, dict):
                value = self._data.get(key, default)
                return json.loads(json.dumps(value, default=_json_default)) if value is not None else default
            return default

    def set(self, key: str, value: Any) -> None:
        def _apply(data: Any) -> None:
            data[key] = value

        self.mutate(_apply)

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return isinstance(self._data, dict) and key in self._data

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def keys(self) -> List[str]:
        with self._lock:
            return list(self._data.keys()) if isinstance(self._data, dict) else []


class JsonListStore(JsonStore):
    """A :class:`JsonStore` whose document is a list instead of a dict."""

    def __init__(self, path: str, indent: int = 2, autosave: bool = True) -> None:
        super().__init__(path, default_factory=list, indent=indent, autosave=autosave)

    def append(self, item: Any) -> None:
        def _apply(data: list) -> None:
            data.append(item)

        self.mutate(_apply)
