"""Advanced, multi-signal emotion recognition.

Adds a fast, dependency-free emotion analyser that complements the heavier
``utils.emotion_detection_engine`` (which loads transformer models at import).
It produces a richer signal - an emotion, a confidence, an intensity, plus
continuous **valence** and **arousal** coordinates - and can fuse text with the
voice-tone probabilities from :mod:`utils.voice_tone_mapper`.

Nothing is removed from the existing engine; this is used as an additional
signal in the conversation pipeline and the avatar/LLM layers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# Canonical emotion names (lowercase to match the rest of the project).
EMOTIONS = [
    "neutral", "happy", "sad", "angry", "surprised", "fearful", "disgusted",
    "excited", "confused", "love", "playful",
]

#: (valence, arousal) coordinates in [-1, 1] for each emotion.
EMOTION_VA: Dict[str, Tuple[float, float]] = {
    "neutral": (0.0, 0.0),
    "happy": (0.8, 0.6),
    "excited": (0.7, 0.9),
    "love": (0.9, 0.4),
    "playful": (0.6, 0.7),
    "surprised": (0.2, 0.8),
    "sad": (-0.7, -0.4),
    "angry": (-0.6, 0.8),
    "fearful": (-0.5, 0.7),
    "disgusted": (-0.8, 0.3),
    "confused": (-0.2, 0.4),
}

_LEXICONS: Dict[str, set] = {
    "happy": {"happy", "joy", "joyful", "glad", "great", "good", "wonderful", "amazing",
              "awesome", "fantastic", "delighted", "pleased", "cheerful", "smile", "yay",
              "haha", "hehe", "lol", "nice", "lovely", "best", "win", "thanks"},
    "excited": {"excited", "thrilled", "pumped", "hyped", "stoked", "eager", "woohoo",
                "let's", "lets", "ready", "amped", "energised", "energized", "wow"},
    "love": {"love", "adore", "cherish", "darling", "sweetheart", "honey", "kiss", "hug",
             "cuddle", "crush", "beautiful", "gorgeous", "dear"},
    "playful": {"playful", "teasing", "cheeky", "silly", "goofy", "funny", "joke", "wink",
                "wicked", "mischievous", "smirk", "haha", "lmao", "prank"},
    "surprised": {"surprised", "shocked", "amazed", "astonished", "stunned", "unbelievable",
                  "whoa", "omg", "incredible", "seriously", "really", "unexpected"},
    "sad": {"sad", "unhappy", "down", "depressed", "miserable", "lonely", "cry", "crying",
            "tears", "heartbroken", "disappointed", "sorry", "gloomy", "miss", "hurt"},
    "angry": {"angry", "mad", "furious", "rage", "annoyed", "irritated", "frustrated",
              "hate", "despise", "stupid", "idiot", "unfair", "grr", "ugh"},
    "fearful": {"scared", "afraid", "frightened", "terrified", "anxious", "worried",
                "nervous", "panicked", "uneasy", "dread", "help"},
    "disgusted": {"disgusted", "gross", "nasty", "yuck", "ew", "eww", "revolting",
                  "vile", "awful", "terrible", "horrible", "bleh"},
    "confused": {"confused", "puzzled", "baffled", "stumped", "lost", "uncertain",
                 "unclear", "huh", "hmm", "idk"},
}

_EMOJI_LEXICONS: Dict[str, set] = {
    "happy": {"😊", "😄", "😃", "😁", "🙂", "😆"},
    "love": {"❤", "❤️", "💕", "💖", "😍", "🥰", "💘"},
    "playful": {"😜", "😝", "😏", "😉", "🤪"},
    "surprised": {"😮", "😲", "😱", "🤯"},
    "sad": {"😢", "😭", "😞", "😔", "💔"},
    "angry": {"😠", "😡", "🤬"},
    "fearful": {"😨", "😰"},
    "disgusted": {"🤢", "🤮", "🙄"},
    "confused": {"😕", "🤔"},
}

#: Map external emotion labels (e.g. voice-tone names) onto our canonical set.
_SYNONYMS: Dict[str, str] = {
    "anger": "angry", "angry": "angry",
    "joy": "happy", "happy": "happy", "happiness": "happy",
    "sadness": "sad", "sad": "sad",
    "fear": "fearful", "fearful": "fearful",
    "disgust": "disgusted", "disgusted": "disgusted",
    "surprise": "surprised", "surprised": "surprised",
    "excitement": "excited", "excited": "excited",
    "confusion": "confused", "confused": "confused",
    "love": "love", "playful": "playful", "neutral": "neutral",
}

_INTENSIFIERS = {"very", "really", "so", "extremely", "super", "incredibly", "absolutely",
                 "totally", "completely", "utterly"}
_NEGATIONS = {"not", "no", "never", "n't", "dont", "don't", "cant", "can't", "wont", "won't"}

_WORD_RE = re.compile(r"[A-Za-z']+")


@dataclass
class EmotionAnalysis:
    emotion: str = "neutral"
    confidence: float = 1.0
    intensity: float = 0.0
    valence: float = 0.0
    arousal: float = 0.0
    scores: Dict[str, float] = field(default_factory=dict)
    signals: Dict[str, Any] = field(default_factory=dict)

    def to_prompt_hint(self) -> str:
        level = "low"
        if self.intensity >= 0.66:
            level = "high"
        elif self.intensity >= 0.33:
            level = "moderate"
        return "The other person seems {0} ({1} intensity, valence {2:+.2f}, arousal {3:+.2f}).".format(
            self.emotion, level, self.valence, self.arousal
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "emotion": self.emotion, "confidence": self.confidence, "intensity": self.intensity,
            "valence": self.valence, "arousal": self.arousal, "scores": self.scores,
        }


def _tokenize(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower())


class AdvancedEmotionAnalyzer:
    def analyze(self, text: str, context: Optional[Dict[str, Any]] = None) -> EmotionAnalysis:
        if not text or not text.strip():
            return EmotionAnalysis()

        lowered = text.lower()
        tokens = _tokenize(text)

        scores: Dict[str, float] = {emotion: 0.0 for emotion in EMOTIONS}

        # 1) Keyword signal with negation + intensifier handling.
        for index, token in enumerate(tokens):
            for emotion, words in _LEXICONS.items():
                if token in words:
                    weight = 1.0
                    window = tokens[max(0, index - 2):index]
                    if any(neg in window for neg in _NEGATIONS):
                        weight *= -0.6  # flipped / dampened by negation
                    if any(word in _INTENSIFIERS for word in window):
                        weight *= 1.5
                    scores[emotion] += weight

        # 2) Emoji signal.
        for emotion, emojis in _EMOJI_LEXICONS.items():
            for emoji in emojis:
                if emoji in text:
                    scores[emotion] += 1.2 * text.count(emoji)

        # 3) Punctuation signals.
        exclamations = text.count("!")
        questions = text.count("?")
        if exclamations:
            # Boost the currently-leading non-neutral emotion, else excitement.
            leader = max(((e, s) for e, s in scores.items() if e != "neutral"), key=lambda kv: kv[1], default=("excited", 0))
            target = leader[0] if leader[1] > 0 else "excited"
            scores[target] += 0.4 * min(exclamations, 3)
        if questions >= 1 and scores["confused"] <= 0 and not tokens:
            scores["confused"] += 0.2

        # 4) Choose the emotion.
        best_emotion, best_score = max(scores.items(), key=lambda kv: kv[1])
        positive_total = sum(value for value in scores.values() if value > 0)
        if best_score <= 0 or positive_total <= 0:
            best_emotion, best_score = "neutral", 0.0

        confidence = (best_score / positive_total) if positive_total > 0 else 1.0

        # 5) Intensity from linguistic features.
        intensity = 0.35
        intensity += min(exclamations * 0.1, 0.3)
        if text.strip().isupper() and len(text.strip()) > 3:
            intensity += 0.2
        if re.search(r"(.)\1{2,}", lowered):
            intensity += 0.15
        if any(word in _INTENSIFIERS for word in tokens):
            intensity += 0.1
        if re.search(r"[!?]{2,}", text):
            intensity += 0.1
        intensity = max(0.0, min(1.0, intensity if best_emotion != "neutral" else 0.15))

        # 6) Valence / arousal.
        valence, arousal = self._valence_arousal(scores, best_emotion, intensity)

        return EmotionAnalysis(
            emotion=best_emotion,
            confidence=round(min(1.0, max(0.0, confidence)), 4),
            intensity=round(intensity, 4),
            valence=round(valence, 4),
            arousal=round(arousal, 4),
            scores={emotion: round(value, 4) for emotion, value in scores.items() if value},
            signals={"exclamations": exclamations, "questions": questions, "tokens": len(tokens)},
        )

    def _valence_arousal(self, scores: Dict[str, float], emotion: str, intensity: float) -> Tuple[float, float]:
        positives = {key: value for key, value in scores.items() if value > 0}
        if not positives:
            return 0.0, 0.0
        total = sum(positives.values())
        valence = sum((value / total) * EMOTION_VA.get(key, (0.0, 0.0))[0] for key, value in positives.items())
        arousal = sum((value / total) * EMOTION_VA.get(key, (0.0, 0.0))[1] for key, value in positives.items())
        # Intensity amplifies arousal a touch.
        arousal = arousal * (0.7 + 0.3 * intensity)
        return max(-1.0, min(1.0, valence)), max(-1.0, min(1.0, arousal))

    def fuse(self, text_analysis: EmotionAnalysis, voice_probabilities: Dict[str, float],
             weights: Optional[Dict[str, float]] = None) -> EmotionAnalysis:
        """Fuse a text analysis with voice-tone probabilities."""

        weights = weights or {"text": 0.7, "voice": 0.3}
        text_weight = weights.get("text", 0.7)
        voice_weight = weights.get("voice", 0.3)

        combined: Dict[str, float] = {}
        for emotion in EMOTIONS:
            combined[emotion] = text_analysis.scores.get(emotion, 0.0) * text_weight

        for emotion, probability in (voice_probabilities or {}).items():
            # Normalise external labels (e.g. voice-tone "anger") to canonical names.
            key = _SYNONYMS.get(emotion.lower(), emotion.lower())
            combined[key] = combined.get(key, 0.0) + probability * voice_weight

        if not any(value > 0 for value in combined.values()):
            return text_analysis

        best_emotion, best_score = max(combined.items(), key=lambda kv: kv[1])
        total = sum(value for value in combined.values() if value > 0) or 1.0
        valence, arousal = self._valence_arousal(combined, best_emotion, text_analysis.intensity)

        return EmotionAnalysis(
            emotion=best_emotion,
            confidence=round(best_score / total, 4),
            intensity=text_analysis.intensity,
            valence=round(valence, 4),
            arousal=round(arousal, 4),
            scores={key: round(value, 4) for key, value in combined.items() if value},
        )


_analyzer_singleton: Optional[AdvancedEmotionAnalyzer] = None


def get_emotion_analyzer() -> AdvancedEmotionAnalyzer:
    global _analyzer_singleton
    if _analyzer_singleton is None:
        _analyzer_singleton = AdvancedEmotionAnalyzer()
    return _analyzer_singleton


def analyze_emotion(text: str, context: Optional[Dict[str, Any]] = None) -> EmotionAnalysis:
    return get_emotion_analyzer().analyze(text, context)
