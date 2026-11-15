"""Persistent, per-user profile store powering personalized LLM prompts.

This replaces the original placeholder implementation. Every user that talks to
the waifu (over Twitch, Discord, Minecraft, the WebUI, ...) gets a durable
profile that tracks:

* first/last seen timestamps and interaction counters
* the topics they talk about most (so the model can lean into their interests)
* a rolling emotional history and sentiment tally
* a lightweight relationship score that grows the more you chat
* free-form notes / preferences that other modules can set

The data is stored as JSON through :mod:`utils.persistence` so it is atomic and
thread safe. The async helpers keep the original ``get_user_context`` /
``update_user_context`` coroutine interface intact (they are awaited from the
Twitch handler) while new synchronous helpers are available for the
Gradio/Discord threads.
"""

from __future__ import annotations

import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from utils.persistence import JsonStore, resolve_data_path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ---------------------------------------------------------------------------
# Lightweight, dependency-free NLP helpers
# ---------------------------------------------------------------------------

# A deliberately small stopword set: we only want *meaningful* topic words.
_STOPWORDS = {
    "the", "and", "for", "you", "your", "yours", "with", "that", "this", "have",
    "has", "had", "are", "was", "were", "will", "would", "can", "could", "should",
    "about", "into", "from", "they", "them", "their", "what", "when", "where",
    "who", "how", "why", "just", "like", "really", "very", "been", "being", "get",
    "got", "here", "there", "yeah", "okay", "ok", "well", "some", "any", "all",
    "not", "but", "its", "it's", "im", "i'm", "dont", "don't", "cant", "can't",
    "wanna", "gonna", "gotta", "much", "many", "more", "most", "also", "than",
    "then", "now", "out", "off", "over", "only", "even", "still", "back", "way",
}

_POSITIVE_WORDS = {
    "love", "loved", "loves", "happy", "glad", "great", "awesome", "amazing",
    "wonderful", "fantastic", "good", "nice", "cool", "fun", "funny", "lol",
    "lmao", "yay", "thanks", "thank", "thankyou", "cute", "sweet", "beautiful",
    "best", "excited", "proud", "welcome", "congrats", "congratulations", "win",
    "yay!", "haha", "hehe", "😊", "😄", "😍", "❤", "🎉", "please", "yes", "please!",
}

_NEGATIVE_WORDS = {
    "hate", "hated", "hates", "sad", "angry", "mad", "upset", "terrible", "awful",
    "bad", "worst", "horrible", "annoying", "annoyed", "tired", "exhausted",
    "depressed", "lonely", "scared", "afraid", "anxious", "stress", "stressed",
    "cry", "crying", "sorry", "unfortunately", "damn", "heck", "no", "never",
    "ugh", "wtf", "broken", "fail", "failed", "problem", "sick", "pain", "hurt",
    "😢", "😭", "😞", "😠", "💔",
}


def normalize_identifier(username: str, platform: str) -> str:
    """Build the stable storage key for a user on a given platform."""

    platform = (platform or "unknown").strip().lower()
    username = (username or "unknown").strip().lower()
    return "{0}:{1}".format(platform, username)


def analyze_sentiment(text: str) -> Tuple[str, float]:
    """Return ``(label, score)`` where score is in ``[-1, 1]``.

    A tiny lexicon based classifier so we never need to call an LLM just to
    label a message. Falls back to neutral when there is no signal.
    """

    if not text:
        return "neutral", 0.0

    lowered = text.lower()
    tokens = [tok.strip(".,!?;:\"'()[]{}") for tok in lowered.split()]

    positive = sum(1 for tok in tokens if tok in _POSITIVE_WORDS)
    negative = sum(1 for tok in tokens if tok in _NEGATIVE_WORDS)

    # Emoji / punctuation give extra weight.
    positive += text.count("!") * 0.1

    total = positive + negative
    if total == 0:
        return "neutral", 0.0

    score = (positive - negative) / max(total, 1)
    if score > 0.15:
        return "positive", max(-1.0, min(1.0, score))
    if score < -0.15:
        return "negative", max(-1.0, min(1.0, score))
    return "neutral", score


def extract_topics(text: str, limit: int = 5) -> List[str]:
    """Extract the most salient keywords from ``text``.

    Length-and-frequency weighted so longer, more specific words win over short
    filler words. Deliberately simple, but good enough to bias prompts toward a
    user's recurring interests.
    """

    if not text:
        return []

    tokens = []
    for raw in text.lower().split():
        token = raw.strip(".,!?;:\"'`()[]{}<>-—*_")
        if len(token) < 4:
            continue
        if token in _STOPWORDS:
            continue
        if token.isdigit():
            continue
        tokens.append(token)

    if not tokens:
        return []

    counts: Dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1

    def weight(item: Tuple[str, int]) -> float:
        word, count = item
        return math.log(1 + count) * (1 + len(word) / 12.0)

    ranked = sorted(counts.items(), key=weight, reverse=True)
    return [word for word, _ in ranked[:limit]]


# ---------------------------------------------------------------------------
# Profile store
# ---------------------------------------------------------------------------

_EMOTION_HISTORY_LIMIT = 100
_NOTES_LIMIT = 50


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_profile(username: str, platform: str) -> Dict[str, Any]:
    now = _utcnow_iso()
    return {
        "username": username,
        "platform": platform,
        "first_seen": now,
        "last_seen": now,
        "interaction_count": 0,
        "message_count": 0,
        "word_count": 0,
        "preferences": {},
        "topics_of_interest": {},
        "emotion_history": [],
        "sentiment": {"positive": 0, "negative": 0, "neutral": 0},
        "relationship_score": 0.0,
        "notes": [],
    }


class UserProfileStore:
    """JSON backed collection of user profiles."""

    def __init__(self, store: Optional[JsonStore] = None) -> None:
        # NB: ``store or ...`` would be wrong here -- JsonStore defines
        # ``__len__``, so an empty store is falsy and would be discarded.
        self._store = store if store is not None else JsonStore(resolve_data_path("user_profiles.json"))

    # -- low level ---------------------------------------------------------
    def _key(self, username: str, platform: str) -> str:
        return normalize_identifier(username, platform)

    def _ensure(self, data: Dict[str, Any], username: str, platform: str) -> Dict[str, Any]:
        key = self._key(username, platform)
        profile = data.get(key)
        if profile is None:
            profile = _default_profile(username, platform)
            data[key] = profile
        return profile

    # -- read --------------------------------------------------------------
    def get_profile(self, username: str, platform: str) -> Optional[Dict[str, Any]]:
        data = self._store.data
        return data.get(self._key(username, platform))

    def get_or_create_profile(self, username: str, platform: str) -> Dict[str, Any]:
        return self._store.mutate(lambda data: dict(self._ensure(data, username, platform)))

    def all_profiles(self) -> Dict[str, Dict[str, Any]]:
        return self._store.data

    def top_users(self, limit: int = 10) -> List[Dict[str, Any]]:
        profiles = list(self._store.data.values())
        profiles.sort(
            key=lambda p: (p.get("interaction_count", 0), p.get("relationship_score", 0)),
            reverse=True,
        )
        return profiles[:limit]

    def relationship_level(self, username: str, platform: str) -> str:
        profile = self.get_profile(username, platform)
        score = profile.get("relationship_score", 0.0) if profile else 0.0
        if score >= 80:
            return "bonded"
        if score >= 50:
            return "close"
        if score >= 25:
            return "friendly"
        if score >= 10:
            return "acquainted"
        return "stranger"

    # -- write -------------------------------------------------------------
    def record_interaction(
        self,
        username: str,
        platform: str,
        message: str = "",
        ai_response: str = "",
        emotion: Optional[str] = None,
        intensity: Optional[float] = None,
        sentiment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Update a profile with a single interaction. Returns the new profile."""

        message = message or ""
        if sentiment is None:
            sentiment, _score = analyze_sentiment(message)

        topics = extract_topics(message)

        def _apply(data: Dict[str, Any]) -> Dict[str, Any]:
            profile = self._ensure(data, username, platform)
            now = _utcnow_iso()
            profile["last_seen"] = now
            profile["interaction_count"] = profile.get("interaction_count", 0) + 1
            if message:
                profile["message_count"] = profile.get("message_count", 0) + 1
                profile["word_count"] = profile.get("word_count", 0) + len(message.split())

            # Topics
            topic_counts = profile.setdefault("topics_of_interest", {})
            for topic in topics:
                topic_counts[topic] = topic_counts.get(topic, 0) + 1
            # Bound the topic table so it cannot grow without limit.
            if len(topic_counts) > 200:
                for topic in sorted(topic_counts, key=topic_counts.get)[:50]:
                    topic_counts.pop(topic, None)

            # Sentiment
            bucket = profile.setdefault("sentiment", {"positive": 0, "negative": 0, "neutral": 0})
            bucket[sentiment] = bucket.get(sentiment, 0) + 1

            # Emotion history (bounded)
            if emotion:
                history = profile.setdefault("emotion_history", [])
                history.append(
                    {
                        "timestamp": now,
                        "emotion": emotion,
                        "intensity": float(intensity) if intensity is not None else None,
                    }
                )
                if len(history) > _EMOTION_HISTORY_LIMIT:
                    del history[: len(history) - _EMOTION_HISTORY_LIMIT]

            # Relationship score: saturating growth, nudged by sentiment.
            base = profile.get("relationship_score", 0.0)
            base += 1.0
            if sentiment == "positive":
                base += 0.5
            elif sentiment == "negative":
                base -= 0.25
            profile["relationship_score"] = round(min(100.0, max(0.0, base)), 2)

            return dict(profile)

        return self._store.mutate(_apply)

    def apply_updates(self, username: str, platform: str, new_data: Dict[str, Any]) -> Dict[str, Any]:
        """Merge arbitrary ``new_data`` (preferences, notes, ...) into a profile."""

        def _apply(data: Dict[str, Any]) -> Dict[str, Any]:
            profile = self._ensure(data, username, platform)
            for key, value in (new_data or {}).items():
                if key in ("preferences", "notes") and isinstance(value, dict):
                    profile.setdefault(key, {})
                    if isinstance(profile[key], dict):
                        profile[key].update(value)
                    else:
                        profile[key] = value
                elif key == "note":
                    notes = profile.setdefault("notes", [])
                    notes.append({"timestamp": _utcnow_iso(), "text": str(value)})
                    if len(notes) > _NOTES_LIMIT:
                        del notes[: len(notes) - _NOTES_LIMIT]
                elif key in ("topic", "topics"):
                    topics = value if isinstance(value, (list, tuple, set)) else [value]
                    counts = profile.setdefault("topics_of_interest", {})
                    for topic in topics:
                        topic = str(topic).strip().lower()
                        if topic:
                            counts[topic] = counts.get(topic, 0) + 1
                else:
                    profile[key] = value
            return dict(profile)

        return self._store.mutate(_apply)

    def add_note(self, username: str, platform: str, text: str) -> None:
        self.apply_updates(username, platform, {"note": text})

    def clear_profile(self, username: str, platform: str) -> bool:
        def _apply(data: Dict[str, Any]) -> bool:
            return data.pop(self._key(username, platform), None) is not None

        return bool(self._store.mutate(_apply))

    # -- prompt helpers ----------------------------------------------------
    def summarize(self, username: str, platform: str) -> str:
        """Return a compact, natural-language summary suitable for an LLM prompt."""

        profile = self.get_profile(username, platform)
        if not profile:
            return "This is a new user."

        top_topics = sorted(
            profile.get("topics_of_interest", {}).items(),
            key=lambda item: item[1],
            reverse=True,
        )[:6]
        topic_str = ", ".join(topic for topic, _ in top_topics) or "nothing yet"

        sentiment = profile.get("sentiment", {})
        dominant_sentiment = "neutral"
        if sentiment:
            dominant_sentiment = max(sentiment, key=sentiment.get)

        level = self.relationship_level(username, platform)
        recent_emotion = ""
        history = profile.get("emotion_history") or []
        if history:
            last = history[-1]
            recent_emotion = " Last detected emotion: {0}.".format(last.get("emotion"))

        return (
            "User '{0}' on {1}. Familiarity: {2} (score {3}). "
            "They have sent {4} messages and their overall tone is {5}. "
            "Topics they talk about most: {6}.{7}"
        ).format(
            profile.get("username", username),
            profile.get("platform", platform),
            level,
            profile.get("relationship_score", 0.0),
            profile.get("message_count", 0),
            dominant_sentiment,
            topic_str,
            recent_emotion,
        )


# Module level singleton used by the rest of the application.
profiles = UserProfileStore()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def get_user_context(username: str, platform: str) -> str:
    """Retrieve a prompt-ready summary of a user's context for personalization.

    Kept asynchronous to preserve the original interface used by the Twitch
    handler. The underlying store is synchronous and fast.
    """

    logging.info(f"Retrieving user context for {username} on {platform}.")
    return profiles.summarize(username, platform)


async def update_user_context(username: str, platform: str, new_data: dict):
    """Update user context with new information."""

    logging.info(f"Updating user context for {username} on {platform}.")
    profiles.apply_updates(username, platform, new_data or {})
    return profiles.get_profile(username, platform)


def record_user_interaction(
    username: str,
    platform: str,
    message: str = "",
    ai_response: str = "",
    emotion: Optional[str] = None,
    intensity: Optional[float] = None,
    sentiment: Optional[str] = None,
) -> Dict[str, Any]:
    """Synchronous convenience wrapper used by non-async handlers."""

    return profiles.record_interaction(
        username,
        platform,
        message=message,
        ai_response=ai_response,
        emotion=emotion,
        intensity=intensity,
        sentiment=sentiment,
    )


def get_user_summary(username: str, platform: str) -> str:
    """Synchronous convenience wrapper around :meth:`UserProfileStore.summarize`."""

    return profiles.summarize(username, platform)


def build_personalization_prompt(username: str, platform: str) -> str:
    """Build an instruction block that nudges the LLM to use the stored profile."""

    summary = get_user_summary(username, platform)
    return (
        "Here is what you already know about the person you are talking to, "
        "use it naturally and never read it back verbatim:\n" + summary
    )
