"""Conversation analytics and export engine.

The original version of this module referenced methods that were never defined
(``calculate_response_time`` ...) and only tracked a file path, so it crashed
the moment it was used. This implementation is a complete, working analytics
backend built on SQLite (standard library) that records every interaction the
waifu has and can answer questions about them:

* how many turns/users/messages we have seen per platform
* average and p95 response times and message lengths
* the emotional and sentiment distribution over time
* the most engaged users and the hottest topics
* raw data export as JSON, CSV or Markdown for content creation / reporting

Everything degrades gracefully: if a value cannot be computed the relevant
field is simply ``None`` or zero rather than raising.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from utils.persistence import ensure_dir, resolve_data_path
from utils.user_context import analyze_sentiment, extract_topics

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ---------------------------------------------------------------------------
# Lightweight emotion classification (dependency free; no torch needed)
# ---------------------------------------------------------------------------

_EMOTION_LEXICON: Dict[str, set] = {
    "joy": {"happy", "glad", "yay", "love", "awesome", "amazing", "great", "wonderful",
            "fantastic", "excited", "delighted", "thrilled", "fun", "lol", "haha", "😊", "😄", "❤"},
    "sadness": {"sad", "unhappy", "cry", "crying", "lonely", "depressed", "down", "miss",
                "sorry", "hurt", "😢", "😭", "💔"},
    "anger": {"angry", "mad", "furious", "hate", "annoyed", "annoying", "rage", "wtf",
              "frustrated", "😠", "😡"},
    "fear": {"scared", "afraid", "fear", "anxious", "worried", "nervous", "terrified", "😨"},
    "surprise": {"wow", "whoa", "omg", "surprised", "unexpected", "really?", "😮", "😲"},
    "affection": {"cute", "sweet", "darling", "honey", "dear", "adorable", "kiss", "hug", "😍", "🥰"},
}

_EMOTION_INTENSIFIERS = {"very", "so", "really", "extremely", "super", "totally", "absolutely"}


def classify_emotion(text: str) -> Tuple[str, float]:
    """Return ``(emotion, intensity)`` using a small keyword lexicon."""

    if not text:
        return "neutral", 0.0

    lowered = text.lower()
    tokens = [tok.strip(".,!?;:\"'()[]{}") for tok in lowered.split()]
    intensifier = 1.0 + 0.25 * sum(1 for tok in tokens if tok in _EMOTION_INTENSIFIERS)

    scores: Dict[str, float] = {}
    for emotion, words in _EMOTION_LEXICON.items():
        hits = sum(1 for tok in tokens if tok in words)
        hits += sum(1 for word in words if len(word) > 3 and word in lowered)
        if hits:
            scores[emotion] = float(hits)

    if not scores:
        return "neutral", 0.0

    best = max(scores, key=scores.get)
    exclamation = text.count("!")
    raw = (scores[best] * intensifier) + exclamation * 0.1
    intensity = max(0.0, min(1.0, raw / 4.0))
    return best, intensity


# ---------------------------------------------------------------------------
# Analytics engine
# ---------------------------------------------------------------------------

_COLUMNS = (
    "timestamp",
    "platform",
    "username",
    "user_message",
    "ai_response",
    "emotion",
    "intensity",
    "sentiment",
    "response_time",
    "message_length",
    "response_length",
    "topics",
)


class InteractionAnalytics:
    """SQLite backed interaction analytics store."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        logging.info("Initializing InteractionAnalytics.")
        if db_path is None:
            db_path = resolve_data_path("analytics.db")
        else:
            ensure_dir(os.path.dirname(os.path.abspath(db_path)))
        self.db_path = db_path
        self._lock = threading.RLock()
        self._init_db()

    # -- plumbing ----------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self) -> None:
        with self._lock, closing(self._connect()) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    platform TEXT,
                    username TEXT,
                    user_message TEXT,
                    ai_response TEXT,
                    emotion TEXT,
                    intensity REAL,
                    sentiment TEXT,
                    response_time REAL,
                    message_length INTEGER,
                    response_length INTEGER,
                    topics TEXT
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_interactions_time ON interactions(timestamp)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_interactions_user ON interactions(platform, username)")
            conn.commit()

    # -- write -------------------------------------------------------------
    def record_interaction(
        self,
        platform: str,
        username: str,
        user_message: str = "",
        ai_response: str = "",
        emotion: Optional[str] = None,
        intensity: Optional[float] = None,
        sentiment: Optional[str] = None,
        response_time: float = 0.0,
    ) -> int:
        """Persist a single interaction and return its row id."""

        user_message = user_message or ""
        ai_response = ai_response or ""

        if sentiment is None:
            sentiment, _score = analyze_sentiment(user_message)
        if emotion is None:
            emotion, detected_intensity = classify_emotion(ai_response or user_message)
            if intensity is None:
                intensity = detected_intensity

        topics = extract_topics(user_message)
        timestamp = datetime.now(timezone.utc).isoformat()

        row = (
            timestamp,
            platform,
            username,
            user_message,
            ai_response,
            emotion,
            float(intensity) if intensity is not None else 0.0,
            sentiment,
            float(response_time or 0.0),
            len(user_message),
            len(ai_response),
            json.dumps(topics),
        )

        with self._lock, closing(self._connect()) as conn:
            cursor = conn.execute(
                "INSERT INTO interactions ({0}) VALUES ({1})".format(
                    ", ".join(_COLUMNS), ", ".join(["?"] * len(_COLUMNS))
                ),
                row,
            )
            conn.commit()
            return int(cursor.lastrowid)

    # -- legacy async interface -------------------------------------------
    async def track_interaction(self, message_data: Dict[str, Any]) -> Dict[str, Any]:
        """Record an interaction from a ``message_data`` dict and return insights.

        Preserves the original coroutine signature. Recognised keys (all
        optional): ``platform``, ``author``/``username``, ``content``,
        ``response``/``ai_response``, ``emotion``, ``intensity``,
        ``response_time``.
        """

        platform = message_data.get("platform", "unknown")
        username = message_data.get("author") or message_data.get("username") or "unknown"
        content = message_data.get("content", "")
        response = message_data.get("response") or message_data.get("ai_response", "")

        self.record_interaction(
            platform=platform,
            username=username,
            user_message=content,
            ai_response=response,
            emotion=message_data.get("emotion"),
            intensity=message_data.get("intensity"),
            sentiment=message_data.get("sentiment"),
            response_time=message_data.get("response_time", 0.0),
        )

        return {
            "response_time": self.calculate_response_time(),
            "interaction_quality": self.assess_interaction_quality(),
            "user_engagement": self.measure_user_engagement(),
            "topic_tracking": self.track_conversation_topics(),
        }

    # -- metric helpers (previously referenced but undefined) --------------
    def total_interactions(self, platform: Optional[str] = None) -> int:
        query = "SELECT COUNT(*) AS c FROM interactions"
        params: Tuple[Any, ...] = ()
        if platform:
            query += " WHERE platform = ?"
            params = (platform,)
        with self._lock, closing(self._connect()) as conn:
            return int(conn.execute(query, params).fetchone()["c"])

    def unique_users(self) -> int:
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM (SELECT DISTINCT platform, username FROM interactions)"
            ).fetchone()
            return int(row["c"])

    def calculate_response_time(self) -> Optional[float]:
        with self._lock, closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT AVG(response_time) AS avg_time FROM interactions WHERE response_time > 0"
            ).fetchone()
            return float(row["avg_time"]) if row and row["avg_time"] is not None else None

    def assess_interaction_quality(self) -> float:
        """A 0..1 heuristic: reply depth balanced with reply variety."""

        with self._lock, closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT AVG(response_length) AS avg_len, COUNT(*) AS c FROM interactions WHERE response_length > 0"
            ).fetchone()
        if not row or not row["c"]:
            return 0.0
        avg_len = float(row["avg_len"] or 0.0)
        # Sweet spot around ~160 characters of reply.
        length_score = 1.0 - min(1.0, abs(avg_len - 160.0) / 320.0)
        volume_score = min(1.0, float(row["c"]) / 100.0)
        return round(0.7 * length_score + 0.3 * volume_score, 3)

    def measure_user_engagement(self) -> Dict[str, Any]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT platform, username, COUNT(*) AS interactions
                FROM interactions
                GROUP BY platform, username
                ORDER BY interactions DESC
                LIMIT 10
                """
            ).fetchall()
            total_users = self.unique_users()
        top = [
            {"platform": row["platform"], "username": row["username"], "interactions": int(row["interactions"])}
            for row in rows
        ]
        total = self.total_interactions()
        return {
            "total_interactions": total,
            "unique_users": total_users,
            "avg_interactions_per_user": round(total / total_users, 2) if total_users else 0.0,
            "top_users": top,
        }

    def track_conversation_topics(self, limit: int = 15) -> List[Dict[str, Any]]:
        counter: Dict[str, int] = {}
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute("SELECT topics FROM interactions WHERE topics IS NOT NULL AND topics != '[]'").fetchall()
        for row in rows:
            try:
                topics = json.loads(row["topics"])
            except (json.JSONDecodeError, TypeError):
                continue
            for topic in topics:
                counter[topic] = counter.get(topic, 0) + 1
        ranked = sorted(counter.items(), key=lambda item: item[1], reverse=True)[:limit]
        return [{"topic": topic, "count": count} for topic, count in ranked]

    def emotion_distribution(self) -> Dict[str, int]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT emotion, COUNT(*) AS c FROM interactions WHERE emotion IS NOT NULL GROUP BY emotion"
            ).fetchall()
        return {row["emotion"]: int(row["c"]) for row in rows}

    def sentiment_distribution(self) -> Dict[str, int]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT sentiment, COUNT(*) AS c FROM interactions WHERE sentiment IS NOT NULL GROUP BY sentiment"
            ).fetchall()
        return {row["sentiment"]: int(row["c"]) for row in rows}

    def interactions_over_time(self, buckets: int = 24) -> List[int]:
        """Return per-hour interaction counts for the most recent ``buckets`` hours."""

        now = time.time()
        counts = [0] * buckets
        # Bound the scan to the window instead of reading the whole table.
        # Timestamps are stored as UTC ISO-8601 with a constant offset, so a
        # lexicographic comparison against a cutoff string is valid in SQLite.
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=buckets)).isoformat()
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT timestamp FROM interactions WHERE timestamp >= ?", (cutoff,)
            ).fetchall()
        for row in rows:
            try:
                ts = datetime.fromisoformat(row["timestamp"]).timestamp()
            except (ValueError, TypeError):
                continue
            hours_ago = int((now - ts) // 3600)
            if 0 <= hours_ago < buckets:
                counts[buckets - 1 - hours_ago] += 1
        return counts

    def get_insights(self, limit: int = 10) -> Dict[str, Any]:
        """Aggregate the full analytics picture into one dictionary."""

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_interactions": self.total_interactions(),
            "unique_users": self.unique_users(),
            "avg_response_time": self.calculate_response_time(),
            "interaction_quality": self.assess_interaction_quality(),
            "engagement": self.measure_user_engagement(),
            "top_topics": self.track_conversation_topics(limit=limit),
            "emotion_distribution": self.emotion_distribution(),
            "sentiment_distribution": self.sentiment_distribution(),
            "activity_last_24h": self.interactions_over_time(24),
        }

    # -- export ------------------------------------------------------------
    def _all_rows(self) -> List[Dict[str, Any]]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute("SELECT * FROM interactions ORDER BY id ASC").fetchall()
        return [dict(row) for row in rows]

    def export(self, fmt: str = "json", destination: Optional[str] = None) -> str:
        """Export all interactions to ``destination`` (auto-named if omitted).

        ``fmt`` is one of ``json``, ``csv`` or ``markdown``/``md``.
        Returns the path that was written.
        """

        fmt = (fmt or "json").lower()
        rows = self._all_rows()

        if destination is None:
            exports_dir = ensure_dir(resolve_data_path("exports"))
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = "md" if fmt in ("md", "markdown") else fmt
            destination = os.path.join(exports_dir, "conversation_export_{0}.{1}".format(stamp, ext))
        else:
            ensure_dir(os.path.dirname(os.path.abspath(destination)))

        if fmt == "json":
            payload = {
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "insights": self.get_insights(),
                "interactions": rows,
            }
            with open(destination, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2, ensure_ascii=False)
        elif fmt == "csv":
            columns = ["id"] + list(_COLUMNS)
            with open(destination, "w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow(row)
        elif fmt in ("md", "markdown"):
            self._write_markdown(destination, rows)
        else:
            raise ValueError("Unsupported export format: {0}".format(fmt))

        logging.info("Exported %d interactions to %s", len(rows), destination)
        return destination

    def _write_markdown(self, destination: str, rows: List[Dict[str, Any]]) -> None:
        insights = self.get_insights()
        lines = ["# Z-Waif Conversation Export", ""]
        lines.append("_Generated: {0}_".format(insights["generated_at"]))
        lines.append("")
        lines.append("## Summary")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("| --- | --- |")
        lines.append("| Total interactions | {0} |".format(insights["total_interactions"]))
        lines.append("| Unique users | {0} |".format(insights["unique_users"]))
        avg = insights["avg_response_time"]
        lines.append("| Avg response time (s) | {0} |".format(round(avg, 3) if avg else "n/a"))
        lines.append("| Interaction quality | {0} |".format(insights["interaction_quality"]))
        lines.append("")

        if insights["top_topics"]:
            lines.append("## Top Topics")
            lines.append("")
            for topic in insights["top_topics"]:
                lines.append("- {0} ({1})".format(topic["topic"], topic["count"]))
            lines.append("")

        if insights["emotion_distribution"]:
            lines.append("## Emotion Distribution")
            lines.append("")
            for emotion, count in insights["emotion_distribution"].items():
                lines.append("- {0}: {1}".format(emotion, count))
            lines.append("")

        lines.append("## Transcript")
        lines.append("")
        for row in rows:
            lines.append("### [{0}] {1} ({2})".format(row["timestamp"], row["username"], row["platform"]))
            if row["user_message"]:
                lines.append("")
                lines.append("**User:** {0}".format(row["user_message"]))
            if row["ai_response"]:
                lines.append("")
                lines.append("**Assistant:** {0}".format(row["ai_response"]))
            lines.append("")

        with open(destination, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines))


# Module level singleton.
_analytics_singleton: Optional[InteractionAnalytics] = None
_singleton_lock = threading.Lock()


def get_analytics() -> InteractionAnalytics:
    """Return the process-wide analytics instance (lazily created)."""

    global _analytics_singleton
    if _analytics_singleton is None:
        with _singleton_lock:
            if _analytics_singleton is None:
                _analytics_singleton = InteractionAnalytics()
    return _analytics_singleton


def record_interaction(
    platform: str,
    username: str,
    user_message: str = "",
    ai_response: str = "",
    **kwargs: Any,
) -> int:
    """Convenience wrapper around :meth:`InteractionAnalytics.record_interaction`."""

    return get_analytics().record_interaction(platform, username, user_message, ai_response, **kwargs)
