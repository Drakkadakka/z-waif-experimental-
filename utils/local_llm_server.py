"""Self-hosted, OpenAI-compatible LLM API backed by the local GPU model.

This is Z-Waif's own replacement for Oobabooga. It exposes the exact subset of
the OpenAI ``/v1/chat/completions`` API that the rest of the application (and
Oobabooga's own clients) already speak, so it is a drop-in target for
:data:`API.Oogabooga_Api_Support.URI`.

Run it standalone::

    python -m utils.local_llm_server --host 127.0.0.1 --port 5001

...or start it from inside the app (see :func:`start_server_in_thread`). Point
``OOBABOOGA_HOST=127.0.0.1:5001`` at it and the whole pipeline keeps working
with no Oobabooga installed.

Endpoints
---------
``POST /v1/chat/completions``   OpenAI-compatible chat completion
``POST /v1/completions``        minimal text completion shim
``GET  /v1/models``             lists the loaded model
``GET  /health``                readiness probe
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

_ENGINES: Dict[str, Any] = {}
_ENGINE_LOCK = threading.Lock()


def configured_models() -> Dict[str, Dict[str, Any]]:
    """Registry of servable models: ``name -> {"path", "device"}``.

    Add extra models with ``LLM_MODELS_JSON`` (a JSON list of
    ``{"name", "path", "device"}`` entries); the default model uses
    ``LLM_MODEL_PATH``. Each named model is served in parallel and selected by
    the OpenAI ``model`` field - this is how co-host personas can run on
    different models.
    """

    models: Dict[str, Dict[str, Any]] = {}
    raw = os.environ.get("LLM_MODELS_JSON", "").strip()
    if raw:
        try:
            for entry in json.loads(raw):
                name = str(entry.get("name") or "").strip()
                if name:
                    models[name] = {
                        "path": entry.get("path") or entry.get("model_path", ""),
                        "device": entry.get("device"),
                    }
        except Exception as exc:
            logging.warning("Invalid LLM_MODELS_JSON: %s", exc)
    models.setdefault("default", {"path": os.environ.get("LLM_MODEL_PATH", ""), "device": os.environ.get("LLM_DEVICE")})

    # Also expose models discovered on disk (loaded from the WebUI / model dir).
    try:
        from utils import model_manager

        for entry in model_manager.scan_available_models():
            models.setdefault(entry["name"], {"path": entry["path"], "device": entry.get("device")})
    except Exception as exc:  # pragma: no cover - discovery is best effort
        logging.debug("Model discovery unavailable: %s", exc)
    return models


def resolve_model(requested: Optional[str]) -> str:
    """Resolve a requested model name (or path) to a registry key."""

    models = configured_models()
    if requested and requested in models:
        return requested
    if requested:
        for name, info in models.items():
            if info.get("path") and info["path"] == requested:
                return name
    return "default"


def _get_engine(model_name: Optional[str] = None) -> Any:
    """Lazily construct (and cache) a local transformers engine per model."""

    name = resolve_model(model_name)
    with _ENGINE_LOCK:
        engine = _ENGINES.get(name)
        if engine is None:
            # Prefer an instance already loaded through the model manager so the
            # WebUI and the API server share the same in-memory model.
            try:
                from utils import model_manager

                engine = model_manager.get_provider(name)
            except Exception:  # pragma: no cover - discovery is optional
                engine = None
            if engine is None:
                from utils.llm_provider import LocalTransformersProvider

                path = configured_models().get(name, {}).get("path") or os.environ.get("LLM_MODEL_PATH")
                engine = LocalTransformersProvider(model_path=path)
            _ENGINES[name] = engine
        return engine


def _model_name(requested: Optional[str] = None) -> str:
    name = resolve_model(requested)
    if name != "default":
        return name
    return os.environ.get("LLM_MODEL_PATH", "local-model")


def _completion_payload(text: str, model: str, prompt_tokens: int = 0, completion_tokens: int = 0) -> Dict[str, Any]:
    return {
        "id": "chatcmpl-{0}".format(uuid.uuid4().hex),
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


def generate_reply(request: Dict[str, Any]) -> str:
    """Core generation used by the HTTP layer and directly by callers."""

    engine = _get_engine(request.get("model"))
    messages: List[Dict[str, str]] = request.get("messages") or []
    if not messages and request.get("prompt"):
        messages = [{"role": "user", "content": request["prompt"]}]

    params: Dict[str, Any] = {}
    if request.get("max_tokens") is not None:
        params["max_tokens"] = request["max_tokens"]
    if request.get("temperature") is not None:
        params["temperature"] = request["temperature"]
    if request.get("top_p") is not None:
        params["top_p"] = request["top_p"]
    if request.get("stop") is not None:
        params["stop"] = request["stop"]

    return engine.generate(messages, **params)


def create_app() -> Any:
    """Build and return the Flask application."""

    try:
        from flask import Flask, jsonify, request
    except ImportError as exc:  # pragma: no cover - Flask is in requirements
        raise RuntimeError("Flask is required to run the local LLM API server") from exc

    app = Flask("zwaif_local_llm")

    @app.route("/health", methods=["GET"])
    def health() -> Any:
        requested = request.args.get("model")
        engine = _get_engine(requested)
        return jsonify(
            {
                "status": "ok",
                "model": _model_name(requested),
                "models": list(configured_models().keys()),
                "loaded": getattr(engine, "is_loaded", False),
                "available": engine.available(),
            }
        )

    @app.route("/v1/models", methods=["GET"])
    def models() -> Any:
        data = [{"id": name, "object": "model", "owned_by": "z-waif"} for name in configured_models().keys()]
        return jsonify({"object": "list", "data": data})

    #
    # Local model management (load/unload) - this is Z-Waif's own way of
    # loading a model onto the local GPU, the equivalent of loading a model in
    # Oobabooga. Mirrors what the WebUI "Model / LLM" tab calls.
    #

    def _model_manager() -> Any:
        from utils import model_manager

        return model_manager

    @app.route("/v1/models/available", methods=["GET"])
    def models_available() -> Any:
        try:
            return jsonify({"object": "list", "data": _model_manager().scan_available_models()})
        except Exception as exc:
            return jsonify({"error": {"message": str(exc)}}), 500

    @app.route("/v1/models/loaded", methods=["GET"])
    def models_loaded() -> Any:
        try:
            return jsonify({"object": "list", "data": _model_manager().loaded_models()})
        except Exception as exc:
            return jsonify({"error": {"message": str(exc)}}), 500

    @app.route("/v1/models/load", methods=["POST"])
    def models_load() -> Any:
        payload = request.get_json(force=True, silent=True) or {}
        try:
            result = _model_manager().load_model(
                name=payload.get("name"),
                path=payload.get("path"),
                device=payload.get("device"),
                load_in_4bit=payload.get("load_in_4bit"),
                load_in_8bit=payload.get("load_in_8bit"),
                backend=payload.get("backend"),
                warm=payload.get("warm", True),
            )
        except Exception as exc:  # pragma: no cover - runtime guard
            return jsonify({"error": {"message": str(exc)}}), 500
        status = 200 if result.get("ok") else 400
        return jsonify(result), status

    @app.route("/v1/models/unload", methods=["POST"])
    def models_unload() -> Any:
        payload = request.get_json(force=True, silent=True) or {}
        try:
            removed = _model_manager().unload_model(payload.get("name"))
        except Exception as exc:  # pragma: no cover
            return jsonify({"error": {"message": str(exc)}}), 500
        return jsonify({"ok": removed, "name": payload.get("name")})

    @app.route("/v1/status", methods=["GET"])
    def status() -> Any:
        try:
            return jsonify(_model_manager().status())
        except Exception as exc:
            return jsonify({"error": {"message": str(exc)}}), 500

    @app.route("/v1/chat/completions", methods=["POST"])
    def chat_completions() -> Any:
        payload = request.get_json(force=True, silent=True) or {}
        try:
            text = generate_reply(payload)
        except Exception as exc:  # pragma: no cover - runtime guard
            logging.error("Generation failed: %s", exc)
            return jsonify({"error": {"message": str(exc), "type": "generation_error"}}), 500

        model = payload.get("model") or _model_name()
        return jsonify(_completion_payload(text, model))

    @app.route("/v1/completions", methods=["POST"])
    def completions() -> Any:
        payload = request.get_json(force=True, silent=True) or {}
        prompt = payload.get("prompt", "")
        if isinstance(prompt, list):
            prompt = prompt[0] if prompt else ""
        try:
            text = generate_reply({"messages": [{"role": "user", "content": prompt}], **payload})
        except Exception as exc:  # pragma: no cover
            return jsonify({"error": {"message": str(exc)}}), 500
        return jsonify(_completion_payload(text, payload.get("model") or _model_name()))

    return app


def start_server_in_thread(host: str = "127.0.0.1", port: int = 5001) -> threading.Thread:
    """Start the API server on a daemon thread and return the thread."""

    app = create_app()

    def _run() -> None:
        from werkzeug.serving import make_server

        server = make_server(host, port, app, threaded=True)
        logging.info("Local LLM API listening on http://%s:%d", host, port)
        server.serve_forever()

    thread = threading.Thread(target=_run, name="local-llm-server", daemon=True)
    thread.start()
    return thread


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Z-Waif local LLM API server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5001)
    args = parser.parse_args(argv)

    app = create_app()
    app.run(host=args.host, port=args.port, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
