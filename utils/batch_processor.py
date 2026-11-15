"""Batch conversation processing.

Process a list of messages (or whole conversation transcripts) through an LLM
offline, with optional concurrency, progress reporting, and export. Useful for
importing old logs, generating bulk replies, or regression-testing prompts.

The generator is injected (``generate_fn``) so this module has no hard
dependency on the LLM stack and is trivially unit testable; by default it uses
:func:`utils.llm_provider.generate` (Oobabooga + local fallback).
"""

from __future__ import annotations

import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from utils.persistence import ensure_dir

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


@dataclass
class BatchItem:
    index: int
    input: str
    output: str = ""
    error: str = ""
    duration: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "input": self.input, "output": self.output,
                "error": self.error, "duration": round(self.duration, 4)}


@dataclass
class BatchResult:
    items: List[BatchItem] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    finished_at: float = 0.0

    @property
    def succeeded(self) -> int:
        return sum(1 for item in self.items if not item.error)

    @property
    def failed(self) -> int:
        return sum(1 for item in self.items if item.error)

    def stats(self) -> Dict[str, Any]:
        durations = [item.duration for item in self.items]
        return {
            "total": len(self.items),
            "succeeded": self.succeeded,
            "failed": self.failed,
            "total_seconds": round((self.finished_at or time.time()) - self.started_at, 3),
            "average_seconds": round(sum(durations) / len(durations), 4) if durations else 0.0,
        }


class BatchProcessor:
    def __init__(self, generate_fn: Optional[Callable[[List[Dict[str, str]]], str]] = None,
                 system_prompt: Optional[str] = None, max_workers: int = 4) -> None:
        self._generate_fn = generate_fn
        self.system_prompt = system_prompt
        self.max_workers = max(1, int(max_workers))

    # -- generation --------------------------------------------------------
    def _generate(self, messages: List[Dict[str, str]]) -> str:
        if self._generate_fn is not None:
            return self._generate_fn(messages)
        from utils.llm_provider import generate

        return generate(messages)

    def _messages_for(self, user_input: str) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": user_input})
        return messages

    # -- processing --------------------------------------------------------
    def process(self, inputs: List[str], concurrency: int = 1,
                on_progress: Optional[Callable[[int, int], None]] = None) -> BatchResult:
        result = BatchResult()
        items: List[Optional[BatchItem]] = [None] * len(inputs)
        workers = max(1, min(concurrency or 1, self.max_workers))
        completed = 0

        def _run(index: int, text: str) -> BatchItem:
            started = time.time()
            try:
                output = self._generate(self._messages_for(text))
                return BatchItem(index, text, output, "", time.time() - started)
            except Exception as exc:
                return BatchItem(index, text, "", str(exc), time.time() - started)

        if workers == 1 or len(inputs) <= 1:
            for index, text in enumerate(inputs):
                items[index] = _run(index, text)
                completed += 1
                if on_progress:
                    on_progress(completed, len(inputs))
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(_run, index, text): index for index, text in enumerate(inputs)}
                for future in as_completed(futures):
                    item = future.result()
                    items[item.index] = item
                    completed += 1
                    if on_progress:
                        on_progress(completed, len(inputs))

        result.items = [item for item in items if item is not None]
        result.finished_at = time.time()
        return result

    def process_conversations(self, conversations: List[List[Dict[str, str]]],
                              concurrency: int = 1) -> BatchResult:
        """Process pre-built message lists directly (no wrapping)."""

        result = BatchResult()
        items: List[Optional[BatchItem]] = [None] * len(conversations)

        def _run(index: int, messages: List[Dict[str, str]]) -> BatchItem:
            started = time.time()
            preview = messages[-1].get("content", "") if messages else ""
            try:
                output = self._generate(messages)
                return BatchItem(index, preview, output, "", time.time() - started)
            except Exception as exc:
                return BatchItem(index, preview, "", str(exc), time.time() - started)

        workers = max(1, min(concurrency or 1, self.max_workers))
        if workers == 1:
            for index, messages in enumerate(conversations):
                items[index] = _run(index, messages)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(_run, index, messages): index for index, messages in enumerate(conversations)}
                for future in as_completed(futures):
                    item = future.result()
                    items[item.index] = item

        result.items = [item for item in items if item is not None]
        result.finished_at = time.time()
        return result

    # -- file IO -----------------------------------------------------------
    @staticmethod
    def read_inputs(path: str) -> List[str]:
        """Read inputs from a ``.txt`` (one per line), ``.json`` (list) or ``.jsonl`` file."""

        extension = os.path.splitext(path)[1].lower()
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            if extension == ".jsonl":
                return [str(json.loads(line).get("content", line)).strip() for line in handle if line.strip()]
            if extension == ".json":
                data = json.load(handle)
                if isinstance(data, list):
                    out = []
                    for entry in data:
                        if isinstance(entry, str):
                            out.append(entry)
                        elif isinstance(entry, dict):
                            out.append(str(entry.get("content", entry.get("message", ""))))
                    return [text for text in out if text]
                return []
            return [line.strip() for line in handle if line.strip()]

    @staticmethod
    def export(result: BatchResult, fmt: str = "json", destination: Optional[str] = None) -> str:
        fmt = (fmt or "json").lower()
        if destination is None:
            directory = ensure_dir(os.path.join(os.getcwd(), "data", "exports"))
            destination = os.path.join(directory, "batch_{0}.{1}".format(int(time.time()), "md" if fmt in ("md", "markdown") else fmt))
        else:
            ensure_dir(os.path.dirname(os.path.abspath(destination)))

        if fmt == "json":
            payload = {"stats": result.stats(), "items": [item.to_dict() for item in result.items]}
            with open(destination, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
        elif fmt in ("md", "markdown"):
            lines = ["# Batch Conversation Export", "", "**Stats:** {0}".format(result.stats()), ""]
            for item in result.items:
                lines.append("## Item {0}".format(item.index))
                lines.append("**Input:** {0}".format(item.input))
                if item.error:
                    lines.append("**Error:** {0}".format(item.error))
                else:
                    lines.append("**Output:** {0}".format(item.output))
                lines.append("")
            with open(destination, "w", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
        else:
            raise ValueError("Unsupported export format: {0}".format(fmt))

        return destination
