"""Browser extension bridge.

A small local HTTP API that a companion browser extension (Chrome/Edge/Firefox,
Manifest V3) can talk to. It receives the current page's context (URL, title,
selected text, extracted page text) and lets the extension ask the waifu about
it ("summarise this page", "what does this say?"), routed through the unified
LLM provider (with the Oobabooga -> local fallback).

The extension files live in ``browser_extension/``. This module is the server
side and is fully additive; nothing else in the app depends on it.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

#: Cap how much page text we keep / send to the model.
MAX_PAGE_CHARS = 6000
MAX_HISTORY = 20


@dataclass
class PageContext:
    url: str = ""
    title: str = ""
    selection: str = ""
    text: str = ""
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {"url": self.url, "title": self.title, "selection": self.selection,
                "text": self.text[:MAX_PAGE_CHARS], "timestamp": self.timestamp}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PageContext":
        return cls(
            url=str(data.get("url", "")), title=str(data.get("title", "")),
            selection=str(data.get("selection", "")), text=str(data.get("text", "")),
            timestamp=float(data.get("timestamp", time.time())),
        )


class BrowserBridge:
    def __init__(self, store: Optional[JsonStore] = None,
                 generate_fn: Optional[Callable[[List[Dict[str, str]]], str]] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("browser_bridge.json"))
        self._generate_fn = generate_fn
        self._lock = threading.RLock()
        data = self._store.data
        self._latest: Optional[PageContext] = None
        if isinstance(data, dict) and data.get("latest"):
            try:
                self._latest = PageContext.from_dict(data["latest"])
            except (TypeError, ValueError):
                self._latest = None

    # -- context -----------------------------------------------------------
    def set_context(self, url: str = "", title: str = "", selection: str = "", text: str = "") -> PageContext:
        context = PageContext(url=url, title=title, selection=selection, text=(text or "")[:MAX_PAGE_CHARS])
        with self._lock:
            self._latest = context

            def _apply(data: Dict[str, Any]) -> None:
                data["latest"] = context.to_dict()
                history = data.setdefault("history", [])
                history.append(context.to_dict())
                if len(history) > MAX_HISTORY:
                    del history[: len(history) - MAX_HISTORY]

            self._store.mutate(_apply)
        return context

    def latest_context(self) -> Optional[PageContext]:
        with self._lock:
            return self._latest

    # -- generation --------------------------------------------------------
    def _generate(self, messages: List[Dict[str, str]]) -> str:
        if self._generate_fn is not None:
            return self._generate_fn(messages)
        from utils.llm_provider import generate

        return generate(messages)

    def _build_messages(self, question: str, context: Optional[PageContext]) -> List[Dict[str, str]]:
        context = context or self._latest
        messages: List[Dict[str, str]] = [{
            "role": "system",
            "content": "You are helping the user understand a web page. Be concise and accurate.",
        }]
        if context is not None:
            page_bits = []
            if context.title:
                page_bits.append("Title: {0}".format(context.title))
            if context.url:
                page_bits.append("URL: {0}".format(context.url))
            if context.selection:
                page_bits.append("Selected text:\n{0}".format(context.selection))
            elif context.text:
                page_bits.append("Page text:\n{0}".format(context.text[:MAX_PAGE_CHARS]))
            messages.append({"role": "user", "content": "Page context:\n{0}".format("\n".join(page_bits))})
        messages.append({"role": "user", "content": question})
        return messages

    def ask(self, question: str, url: Optional[str] = None) -> Dict[str, Any]:
        context = self._latest
        if url and (context is None or context.url != url):
            context = PageContext(url=url)
        try:
            answer = self._generate(self._build_messages(question, context))
            return {"ok": True, "answer": answer, "url": context.url if context else ""}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def summarize(self) -> Dict[str, Any]:
        return self.ask("Summarise this page in a few sentences.")

    def status(self) -> Dict[str, Any]:
        context = self._latest
        return {
            "has_context": context is not None,
            "url": context.url if context else "",
            "title": context.title if context else "",
        }


def create_app(bridge: Optional[BrowserBridge] = None) -> Any:
    try:
        from flask import Flask, jsonify, request
    except ImportError as exc:  # pragma: no cover - Flask is in requirements
        raise RuntimeError("Flask is required to run the browser bridge server") from exc

    bridge = bridge or get_browser_bridge()
    app = Flask("zwaif_browser_bridge")

    @app.after_request
    def _cors(response):  # allow the extension (any origin) to talk to us
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.route("/health", methods=["GET", "OPTIONS"])
    def health():
        return jsonify({"status": "ok", **bridge.status()})

    @app.route("/api/context", methods=["POST", "OPTIONS"])
    def set_context():
        payload = request.get_json(force=True, silent=True) or {}
        context = bridge.set_context(
            url=payload.get("url", ""), title=payload.get("title", ""),
            selection=payload.get("selection", ""), text=payload.get("text", ""),
        )
        return jsonify({"ok": True, "url": context.url})

    @app.route("/api/context", methods=["GET"])
    def get_context():
        context = bridge.latest_context()
        return jsonify(context.to_dict() if context else {})

    @app.route("/api/ask", methods=["POST", "OPTIONS"])
    def ask():
        payload = request.get_json(force=True, silent=True) or {}
        return jsonify(bridge.ask(payload.get("question", ""), url=payload.get("url")))

    @app.route("/api/summarize", methods=["POST", "OPTIONS"])
    def summarize():
        return jsonify(bridge.summarize())

    return app


def start_server_in_thread(host: str = "127.0.0.1", port: int = 8765) -> threading.Thread:
    app = create_app()

    def _run() -> None:
        from werkzeug.serving import make_server

        server = make_server(host, port, app, threaded=True)
        logging.info("Browser bridge listening on http://%s:%d", host, port)
        server.serve_forever()

    thread = threading.Thread(target=_run, name="browser-bridge", daemon=True)
    thread.start()
    return thread


_singleton: Optional[BrowserBridge] = None
_lock = threading.Lock()


def get_browser_bridge() -> BrowserBridge:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = BrowserBridge()
    return _singleton
