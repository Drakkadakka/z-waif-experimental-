"""Adaptive learning from feedback and interaction signals.

Turns passive feedback (ratings) and interaction signals (message length,
response time, sentiment) into concrete, bounded adjustments that other modules
can consume: topic boosts, a temperature offset, a preferred reply length and a
verbosity hint. Everything is deterministic and persisted, so behaviour evolves
predictably rather than drifting randomly.

Additive: it complements :mod:`utils.feedback_system` (which only records) by
actually learning from what was recorded.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from utils.persistence import JsonStore, resolve_data_path

_MAX_SAMPLES = 500


def normalize_rating(rating: float) -> float:
    """Normalise a rating from 0..1, 0..5 or -1..1 into 0..1."""

    rating = float(rating)
    if rating < 0:
        return max(0.0, min(1.0, (rating + 1.0) / 2.0))
    if rating > 1.0:
        return max(0.0, min(1.0, rating / 5.0))
    return max(0.0, min(1.0, rating))


@dataclass
class Adjustments:
    topic_boosts: Dict[str, float] = field(default_factory=dict)
    temperature_offset: float = 0.0
    preferred_length: str = "medium"
    verbosity_hint: str = ""
    global_rating: float = 0.5
    samples: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic_boosts": self.topic_boosts,
            "temperature_offset": self.temperature_offset,
            "preferred_length": self.preferred_length,
            "verbosity_hint": self.verbosity_hint,
            "global_rating": self.global_rating,
            "samples": self.samples,
        }


class AdaptiveLearner:
    def __init__(self, store: Optional[JsonStore] = None) -> None:
        self._store = store if store is not None else JsonStore(resolve_data_path("adaptive_learning.json"))
        self._lock = threading.RLock()

    # -- state helpers -----------------------------------------------------
    def _state(self) -> Dict[str, Any]:
        data = self._store.data
        if not isinstance(data, dict):
            return {}
        data.setdefault("ratings", [])
        data.setdefault("topics", {})
        data.setdefault("signals", {"message_length": [], "response_time": []})
        return data

    # -- recording ---------------------------------------------------------
    def record_feedback(self, subject: str, rating: float, tags: Optional[List[str]] = None) -> None:
        value = normalize_rating(rating)

        def _apply(data: Dict[str, Any]) -> None:
            ratings = data.setdefault("ratings", [])
            ratings.append({"subject": subject, "rating": value, "timestamp": time.time()})
            if len(ratings) > _MAX_SAMPLES:
                del ratings[: len(ratings) - _MAX_SAMPLES]

            topics = data.setdefault("topics", {})
            for tag in (tags or []):
                tag = str(tag).lower()
                bucket = topics.setdefault(tag, {"sum": 0.0, "count": 0})
                bucket["sum"] += value
                bucket["count"] += 1

        with self._lock:
            self._store.mutate(_apply)

    def record_signal(self, kind: str, value: float) -> None:
        def _apply(data: Dict[str, Any]) -> None:
            signals = data.setdefault("signals", {})
            series = signals.setdefault(kind, [])
            series.append(float(value))
            if len(series) > _MAX_SAMPLES:
                del series[: len(series) - _MAX_SAMPLES]

        with self._lock:
            self._store.mutate(_apply)

    # -- learning ----------------------------------------------------------
    def learn(self) -> Adjustments:
        """Compute the current adjustments from recorded data."""

        state = self._state()
        ratings = state.get("ratings", [])
        topics = state.get("topics", {})
        signals = state.get("signals", {})

        global_rating = (sum(r["rating"] for r in ratings) / len(ratings)) if ratings else 0.5

        # Topic boosts: how each topic's average rating compares with the global.
        topic_boosts: Dict[str, float] = {}
        for topic, bucket in topics.items():
            count = bucket.get("count", 0)
            if count <= 0:
                continue
            average = bucket.get("sum", 0.0) / count
            boost = (average - global_rating) * 2.0
            topic_boosts[topic] = round(max(-0.5, min(0.5, boost)), 4)

        # Temperature: if ratings are low, add variety; if high, stay the course.
        if len(ratings) >= 3:
            if global_rating < 0.4:
                temperature_offset = 0.1
            elif global_rating > 0.75:
                temperature_offset = -0.05
            else:
                temperature_offset = 0.0
        else:
            temperature_offset = 0.0

        # Preferred length from observed message lengths.
        lengths = signals.get("message_length", [])
        if lengths:
            average_length = sum(lengths) / len(lengths)
            if average_length < 6:
                preferred_length = "short"
            elif average_length <= 18:
                preferred_length = "medium"
            else:
                preferred_length = "detailed"
        else:
            preferred_length = "medium"

        hints = {
            "short": "Keep replies brief.",
            "medium": "Keep replies to a sentence or two.",
            "detailed": "A slightly longer, richer reply is welcome.",
        }

        return Adjustments(
            topic_boosts=topic_boosts,
            temperature_offset=temperature_offset,
            preferred_length=preferred_length,
            verbosity_hint=hints[preferred_length],
            global_rating=round(global_rating, 4),
            samples=len(ratings),
        )

    def adjustments(self) -> Adjustments:
        return self.learn()

    def suggestions(self) -> List[str]:
        adjustments = self.learn()
        out: List[str] = []
        if adjustments.samples < 3:
            out.append("Not enough feedback yet - keep interacting to learn preferences.")
        if adjustments.temperature_offset > 0:
            out.append("Ratings are low; increasing reply variety.")
        elif adjustments.temperature_offset < 0:
            out.append("Ratings are strong; holding the current style.")
        out.append("Preferred reply length: {0}.".format(adjustments.preferred_length))
        for topic, boost in sorted(adjustments.topic_boosts.items(), key=lambda kv: kv[1], reverse=True)[:5]:
            direction = "more" if boost >= 0 else "less"
            out.append("Talk {0} about '{1}' (boost {2:+.2f}).".format(direction, topic, boost))
        return out

    def status(self) -> Dict[str, Any]:
        adjustments = self.learn()
        return adjustments.to_dict()


_singleton: Optional[AdaptiveLearner] = None
_lock = threading.Lock()


def get_adaptive_learner() -> AdaptiveLearner:
    global _singleton
    if _singleton is None:
        with _lock:
            if _singleton is None:
                _singleton = AdaptiveLearner()
    return _singleton
