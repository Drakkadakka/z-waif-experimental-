"""
Advanced Emotion Detection Engine for Z-WAIF Avatar Systems
Analyzes text, voice, and visual inputs to detect emotions for automatic avatar control
Supports both VTube Studio and VNyan with confidence scoring and multi-modal fusion.
"""

import re
import os
import json
import numpy as np
from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass, field
from enum import Enum
import threading
import time
from collections import deque, defaultdict
import math

# ML imports with fallbacks
try:
    import torch
    from transformers import pipeline, AutoTokenizer, AutoModel
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False

try:
    import librosa
    import soundfile as sf
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False

from .enhanced_logging import avatar_logger, LogLevel, LogCategory
from .avatar_config_manager import get_config

class EmotionType(Enum):
    """Universal emotion types supported by both VTube and VNyan"""
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SAD = "sad"
    ANGRY = "angry"
    SURPRISED = "surprised"
    FEARFUL = "fearful"
    DISGUSTED = "disgusted"
    CONTEMPTUOUS = "contemptuous"
    EMBARRASSED = "embarrassed"
    EXCITED = "excited"
    CONFUSED = "confused"
    FRUSTRATED = "frustrated"
    HOPEFUL = "hopeful"
    PROUD = "proud"
    RELIEVED = "relieved"
    ENVIOUS = "envious"
    GUILTY = "guilty"
    ASHAMED = "ashamed"
    PLAYFUL = "playful"
    CONFIDENT = "confident"
    SLEEPY = "sleepy"
    LOVE = "love"
    MISCHIEVOUS = "mischievous"
    DETERMINED = "determined"

class EmotionModality(Enum):
    """Types of input for emotion detection"""
    TEXT = "text"
    VOICE = "voice"
    VISUAL = "visual"
    COMBINED = "combined"

@dataclass
class EmotionResult:
    """Result of emotion detection"""
    emotion: EmotionType
    confidence: float
    intensity: float
    modality: EmotionModality
    raw_scores: Dict[EmotionType, float] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

@dataclass
class EmotionHistory:
    """Tracks emotion history for smoothing and patterns"""
    emotion: EmotionType
    confidence: float
    intensity: float
    timestamp: float
    duration: float = 0.0

class TextEmotionDetector:
    """Text-based emotion detection using multiple methods"""
    
    def __init__(self):
        self.emotion_keywords = {
            EmotionType.HAPPY: [
                "happy", "joy", "excited", "cheerful", "delighted", "pleased", "glad", "euphoric",
                "elated", "thrilled", "overjoyed", "blissful", "ecstatic", "jubilant", "merry",
                "upbeat", "positive", "wonderful", "amazing", "fantastic", "great", "awesome",
                "love", "adore", "enjoy", "smile", "laugh", "giggle", "celebrate", "yay", "woohoo",
                "haha", "lol", "xd", ":)", ":d", "^_^", "😊", "😄", "😃", "😁", "🥰", "😍"
            ],
            EmotionType.SAD: [
                "sad", "unhappy", "depressed", "sorrowful", "melancholy", "gloomy", "miserable",
                "dejected", "downcast", "heartbroken", "devastated", "grief", "mourn", "weep",
                "cry", "tear", "sob", "wail", "despair", "hopeless", "lonely", "blue", "down",
                "disappointed", "hurt", "pain", "ache", "suffer", "tragedy", "loss", ":(", ":'(",
                "😢", "😭", "😞", "😔", "💔", "😿"
            ],
            EmotionType.ANGRY: [
                "angry", "mad", "furious", "rage", "livid", "irate", "enraged", "outraged",
                "infuriated", "incensed", "annoyed", "irritated", "frustrated", "aggravated",
                "pissed", "upset", "hostile", "aggressive", "violent", "hate", "despise", "loathe",
                "disgusted", "appalled", "indignant", "resentful", "bitter", "grr", "grrr",
                "damn", "hell", "shit", "fuck", ">:(", "😠", "😡", "🤬", "👿", "💢"
            ],
            EmotionType.SURPRISED: [
                "surprised", "shocked", "amazed", "astonished", "stunned", "astounded", "bewildered",
                "dumbfounded", "flabbergasted", "speechless", "wow", "omg", "whoa", "incredible",
                "unbelievable", "unexpected", "sudden", "startled", "taken aback", "blown away",
                "mind-blown", "wtf", "what", "no way", "seriously", "really", "😲", "😱", "🤯", "😮"
            ],
            EmotionType.FEARFUL: [
                "scared", "afraid", "frightened", "terrified", "petrified", "horrified", "alarmed",
                "worried", "anxious", "nervous", "panicked", "paranoid", "spooked", "startled",
                "intimidated", "threatened", "vulnerable", "insecure", "uneasy", "apprehensive",
                "dread", "terror", "horror", "nightmare", "creepy", "scary", "eek", "help",
                "😨", "😰", "😱", "🙀", "😵"
            ],
            EmotionType.DISGUSTED: [
                "disgusted", "revolted", "repulsed", "sickened", "nauseated", "grossed out",
                "appalled", "horrified", "offended", "outraged", "disgusting", "gross", "nasty",
                "vile", "repugnant", "abhorrent", "loathsome", "detestable", "awful", "terrible",
                "horrible", "yuck", "ew", "eww", "bleh", "ugh", "🤢", "🤮", "😵", "🙄"
            ],
            EmotionType.EXCITED: [
                "excited", "thrilled", "pumped", "hyped", "enthusiastic", "eager", "energetic",
                "animated", "vibrant", "spirited", "lively", "dynamic", "exhilarated", "electrified",
                "charged", "fired up", "psyched", "stoked", "amped", "ready", "let's go", "yeah",
                "woohoo", "awesome", "amazing", "🤩", "😆", "🎉", "🔥", "⚡"
            ],
            EmotionType.CONFUSED: [
                "confused", "puzzled", "baffled", "perplexed", "bewildered", "mystified", "stumped",
                "lost", "uncertain", "unclear", "ambiguous", "vague", "muddled", "mixed up",
                "don't understand", "what", "huh", "hmm", "how", "why", "wtf", "idk", "???",
                "😕", "🤔", "😵‍💫", "🙄"
            ],
            EmotionType.LOVE: [
                "love", "adore", "cherish", "treasure", "devoted", "affection", "romance", "passion",
                "crush", "infatuation", "smitten", "enamored", "heart", "sweetheart", "darling",
                "honey", "baby", "kiss", "hug", "cuddle", "valentine", "💕", "💖", "💗", "💘",
                "💝", "💞", "💟", "❤️", "💜", "💙", "💚", "💛", "🧡"
            ],
            EmotionType.PLAYFUL: [
                "playful", "mischievous", "cheeky", "teasing", "fun", "silly", "goofy", "witty",
                "sarcastic", "joke", "humor", "funny", "laugh", "giggle", "chuckle", "smirk",
                "wink", "tease", "prank", "trick", "game", "play", "hehe", "haha", "lmao",
                "😏", "😜", "😝", "🤪", "😋", "🙃", "😉"
            ]
        }
        
        self.emotion_patterns = {
            EmotionType.HAPPY: [
                r"\b(so|very|really|extremely)\s+(happy|excited|pleased|glad)\b",
                r"\b(feeling|am|i'm)\s+(great|amazing|wonderful|fantastic)\b",
                r"\b(love|adore|enjoy)\s+(this|that|it)\b"
            ],
            EmotionType.SAD: [
                r"\b(so|very|really|extremely)\s+(sad|depressed|down|hurt)\b",
                r"\b(feeling|am|i'm)\s+(terrible|awful|horrible|miserable)\b",
                r"\b(can't|cannot)\s+(stop|help)\s+(crying|weeping)\b"
            ],
            EmotionType.ANGRY: [
                r"\b(so|very|really|extremely)\s+(angry|mad|furious|pissed)\b",
                r"\b(i|I)\s+(hate|despise|loathe)\b",
                r"\b(makes me|making me)\s+(angry|mad|furious)\b"
            ]
        }
        
        self.load_ml_models()
    
    def load_ml_models(self):
        """Load ML models for emotion detection"""
        self.emotion_pipeline = None
        self.sentiment_pipeline = None
        
        if TRANSFORMERS_AVAILABLE:
            try:
                # Try to load emotion classification model
                self.emotion_pipeline = pipeline(
                    "text-classification",
                    model="j-hartmann/emotion-english-distilroberta-base",
                    device=0 if torch.cuda.is_available() else -1
                )
                
                # Load sentiment analysis as backup
                self.sentiment_pipeline = pipeline(
                    "sentiment-analysis",
                    model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                    device=0 if torch.cuda.is_available() else -1
                )
                
                avatar_logger.emotion(LogLevel.INFO, "ML emotion models loaded successfully")
                
            except Exception as e:
                avatar_logger.emotion(LogLevel.WARNING, f"Failed to load ML models: {e}")
                self.emotion_pipeline = None
                self.sentiment_pipeline = None
    
    def detect_emotion(self, text: str, context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """Detect emotion from text using multiple methods"""
        if not text or not text.strip():
            return EmotionResult(
                emotion=EmotionType.NEUTRAL,
                confidence=1.0,
                intensity=0.0,
                modality=EmotionModality.TEXT
            )
        
        text = text.lower().strip()
        
        # Combine multiple detection methods
        keyword_scores = self._detect_keywords(text)
        pattern_scores = self._detect_patterns(text)
        ml_scores = self._detect_ml(text)
        sentiment_scores = self._detect_sentiment(text)
        
        # Weighted combination
        final_scores = defaultdict(float)
        
        # Weight the different methods
        weights = {
            'keywords': 0.3,
            'patterns': 0.2,
            'ml': 0.4,
            'sentiment': 0.1
        }
        
        for emotion in EmotionType:
            final_scores[emotion] = (
                keyword_scores.get(emotion, 0.0) * weights['keywords'] +
                pattern_scores.get(emotion, 0.0) * weights['patterns'] +
                ml_scores.get(emotion, 0.0) * weights['ml'] +
                sentiment_scores.get(emotion, 0.0) * weights['sentiment']
            )
        
        # Find best emotion
        best_emotion = max(final_scores, key=final_scores.get)
        confidence = final_scores[best_emotion]
        
        # Calculate intensity based on linguistic features
        intensity = self._calculate_intensity(text, best_emotion)
        
        # Apply confidence threshold
        if confidence < 0.3:
            best_emotion = EmotionType.NEUTRAL
            confidence = 1.0 - confidence  # Invert for neutral
            intensity = 0.2
        
        return EmotionResult(
            emotion=best_emotion,
            confidence=min(confidence, 1.0),
            intensity=min(intensity, 1.0),
            modality=EmotionModality.TEXT,
            raw_scores=dict(final_scores),
            context=context or {}
        )
    
    def _detect_keywords(self, text: str) -> Dict[EmotionType, float]:
        """Detect emotions using keyword matching"""
        scores = defaultdict(float)
        words = re.findall(r'\b\w+\b', text.lower())
        
        for emotion, keywords in self.emotion_keywords.items():
            matches = sum(1 for word in words if word in keywords)
            if matches > 0:
                scores[emotion] = min(matches * 0.3, 1.0)
        
        return scores
    
    def _detect_patterns(self, text: str) -> Dict[EmotionType, float]:
        """Detect emotions using regex patterns"""
        scores = defaultdict(float)
        
        for emotion, patterns in self.emotion_patterns.items():
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    scores[emotion] += 0.4
        
        return {k: min(v, 1.0) for k, v in scores.items()}
    
    def _detect_ml(self, text: str) -> Dict[EmotionType, float]:
        """Detect emotions using ML models"""
        scores = defaultdict(float)
        
        if self.emotion_pipeline:
            try:
                results = self.emotion_pipeline(text)
                
                # Map model outputs to our emotion types
                emotion_mapping = {
                    'joy': EmotionType.HAPPY,
                    'happiness': EmotionType.HAPPY,
                    'sadness': EmotionType.SAD,
                    'anger': EmotionType.ANGRY,
                    'fear': EmotionType.FEARFUL,
                    'surprise': EmotionType.SURPRISED,
                    'disgust': EmotionType.DISGUSTED,
                    'love': EmotionType.LOVE,
                    'excitement': EmotionType.EXCITED,
                    'confusion': EmotionType.CONFUSED
                }
                
                for result in results:
                    label = result['label'].lower()
                    score = result['score']
                    
                    if label in emotion_mapping:
                        scores[emotion_mapping[label]] = score
                
            except Exception as e:
                avatar_logger.emotion(LogLevel.DEBUG, f"ML emotion detection failed: {e}")
        
        return scores
    
    def _detect_sentiment(self, text: str) -> Dict[EmotionType, float]:
        """Detect basic sentiment and map to emotions"""
        scores = defaultdict(float)
        
        if TEXTBLOB_AVAILABLE:
            try:
                blob = TextBlob(text)
                polarity = blob.sentiment.polarity
                subjectivity = blob.sentiment.subjectivity
                
                if polarity > 0.1:
                    scores[EmotionType.HAPPY] = min(polarity * subjectivity, 1.0)
                elif polarity < -0.1:
                    scores[EmotionType.SAD] = min(abs(polarity) * subjectivity, 1.0)
                
            except Exception as e:
                avatar_logger.emotion(LogLevel.DEBUG, f"TextBlob sentiment failed: {e}")
        
        if self.sentiment_pipeline:
            try:
                result = self.sentiment_pipeline(text)[0]
                label = result['label'].lower()
                score = result['score']
                
                if 'positive' in label:
                    scores[EmotionType.HAPPY] = max(scores[EmotionType.HAPPY], score * 0.7)
                elif 'negative' in label:
                    scores[EmotionType.SAD] = max(scores[EmotionType.SAD], score * 0.7)
                
            except Exception as e:
                avatar_logger.emotion(LogLevel.DEBUG, f"ML sentiment detection failed: {e}")
        
        return scores
    
    def _calculate_intensity(self, text: str, emotion: EmotionType) -> float:
        """Calculate emotion intensity based on linguistic features"""
        intensity = 0.5  # Base intensity
        
        # Exclamation marks increase intensity
        intensity += min(text.count('!') * 0.1, 0.3)
        
        # All caps increases intensity
        if text.isupper() and len(text) > 3:
            intensity += 0.2
        
        # Repeated letters (e.g., "soooo happy")
        if re.search(r'(.)\1{2,}', text):
            intensity += 0.15
        
        # Intensifier words
        intensifiers = ['very', 'really', 'extremely', 'super', 'so', 'incredibly', 'absolutely']
        for word in intensifiers:
            if word in text.lower():
                intensity += 0.1
        
        # Multiple punctuation
        if re.search(r'[!?]{2,}', text):
            intensity += 0.15
        
        return min(intensity, 1.0)

class VoiceEmotionDetector:
    """Voice-based emotion detection using audio features"""
    
    def __init__(self):
        self.sample_rate = 22050
        self.audio_available = AUDIO_AVAILABLE
        
        if not self.audio_available:
            avatar_logger.emotion(LogLevel.WARNING, "Audio libraries not available, voice emotion detection disabled")
    
    def detect_emotion(self, audio_data: Union[str, np.ndarray], context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """Detect emotion from voice audio"""
        if not self.audio_available:
            return EmotionResult(
                emotion=EmotionType.NEUTRAL,
                confidence=0.0,
                intensity=0.0,
                modality=EmotionModality.VOICE
            )
        
        try:
            # Load audio if path provided
            if isinstance(audio_data, str):
                y, sr = librosa.load(audio_data, sr=self.sample_rate)
            else:
                y, sr = audio_data, self.sample_rate
            
            # Extract features
            features = self._extract_audio_features(y, sr)
            
            # Classify emotion based on features
            emotion_scores = self._classify_audio_emotion(features)
            
            best_emotion = max(emotion_scores, key=emotion_scores.get)
            confidence = emotion_scores[best_emotion]
            intensity = self._calculate_voice_intensity(features)
            
            return EmotionResult(
                emotion=best_emotion,
                confidence=confidence,
                intensity=intensity,
                modality=EmotionModality.VOICE,
                raw_scores=emotion_scores,
                context=context or {}
            )
            
        except Exception as e:
            avatar_logger.emotion(LogLevel.ERROR, f"Voice emotion detection failed: {e}")
            return EmotionResult(
                emotion=EmotionType.NEUTRAL,
                confidence=0.0,
                intensity=0.0,
                modality=EmotionModality.VOICE
            )
    
    def _extract_audio_features(self, y: np.ndarray, sr: int) -> Dict[str, float]:
        """Extract audio features for emotion detection"""
        features = {}
        
        # Pitch features
        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        pitch_mean = np.mean(pitches[pitches > 0]) if len(pitches[pitches > 0]) > 0 else 0
        pitch_std = np.std(pitches[pitches > 0]) if len(pitches[pitches > 0]) > 0 else 0
        
        features['pitch_mean'] = pitch_mean
        features['pitch_std'] = pitch_std
        
        # Energy features
        rms = librosa.feature.rms(y=y)[0]
        features['energy_mean'] = np.mean(rms)
        features['energy_std'] = np.std(rms)
        
        # Spectral features
        spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
        features['spectral_centroid_mean'] = np.mean(spectral_centroids)
        
        spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
        features['spectral_rolloff_mean'] = np.mean(spectral_rolloff)
        
        # MFCC features
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        for i in range(13):
            features[f'mfcc_{i}_mean'] = np.mean(mfccs[i])
        
        # Zero crossing rate
        zcr = librosa.feature.zero_crossing_rate(y)
        features['zcr_mean'] = np.mean(zcr)
        
        return features
    
    def _classify_audio_emotion(self, features: Dict[str, float]) -> Dict[EmotionType, float]:
        """Classify emotion based on audio features using rule-based approach"""
        scores = defaultdict(float)
        
        # High pitch, high energy -> Excited/Happy
        if features['pitch_mean'] > 200 and features['energy_mean'] > 0.1:
            scores[EmotionType.EXCITED] = 0.7
            scores[EmotionType.HAPPY] = 0.6
        
        # Low pitch, low energy -> Sad
        elif features['pitch_mean'] < 150 and features['energy_mean'] < 0.05:
            scores[EmotionType.SAD] = 0.6
        
        # High energy, high spectral centroid -> Angry
        elif features['energy_mean'] > 0.15 and features['spectral_centroid_mean'] > 2000:
            scores[EmotionType.ANGRY] = 0.6
        
        # Variable pitch -> Surprised
        elif features['pitch_std'] > 50:
            scores[EmotionType.SURPRISED] = 0.5
        
        # Default to neutral if no strong indicators
        if not scores:
            scores[EmotionType.NEUTRAL] = 0.8
        
        return dict(scores)
    
    def _calculate_voice_intensity(self, features: Dict[str, float]) -> float:
        """Calculate emotion intensity from voice features"""
        intensity = 0.5
        
        # Energy contributes to intensity
        if features['energy_mean'] > 0.1:
            intensity += min(features['energy_mean'] * 2, 0.3)
        
        # Pitch variation contributes to intensity
        if features['pitch_std'] > 30:
            intensity += min(features['pitch_std'] / 100, 0.2)
        
        return min(intensity, 1.0)

class EmotionDetectionEngine:
    """Main emotion detection engine combining multiple modalities"""
    
    def __init__(self):
        self.text_detector = TextEmotionDetector()
        self.voice_detector = VoiceEmotionDetector()
        
        # History tracking
        self.emotion_history = deque(maxlen=100)
        self.current_emotion = EmotionType.NEUTRAL
        self.emotion_start_time = time.time()
        
        # Configuration
        self.config = get_config()
        self.smoothing_enabled = True
        self.history_weight = 0.3
        
        # Thread safety
        self._lock = threading.Lock()
        
        avatar_logger.emotion(LogLevel.INFO, "Emotion Detection Engine initialized")
    
    def detect_text_emotion(self, text: str, context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """Detect emotion from text input"""
        result = self.text_detector.detect_emotion(text, context)
        self._update_history(result)
        return result
    
    def detect_voice_emotion(self, audio_data: Union[str, np.ndarray], context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """Detect emotion from voice input"""
        result = self.voice_detector.detect_emotion(audio_data, context)
        self._update_history(result)
        return result
    
    def detect_combined_emotion(self, text: Optional[str] = None, audio_data: Optional[Union[str, np.ndarray]] = None, 
                              weights: Optional[Dict[str, float]] = None, context: Optional[Dict[str, Any]] = None) -> EmotionResult:
        """Detect emotion from multiple input modalities"""
        results = []
        
        # Default weights
        if weights is None:
            weights = {'text': 0.7, 'voice': 0.3}
        
        # Detect from available inputs
        if text:
            text_result = self.text_detector.detect_emotion(text, context)
            results.append((text_result, weights.get('text', 0.7)))
        
        if audio_data is not None:
            voice_result = self.voice_detector.detect_emotion(audio_data, context)
            results.append((voice_result, weights.get('voice', 0.3)))
        
        if not results:
            return EmotionResult(
                emotion=EmotionType.NEUTRAL,
                confidence=1.0,
                intensity=0.0,
                modality=EmotionModality.COMBINED
            )
        
        # Combine results
        combined_scores = defaultdict(float)
        total_weight = sum(weight for _, weight in results)
        
        for result, weight in results:
            normalized_weight = weight / total_weight
            for emotion, score in result.raw_scores.items():
                combined_scores[emotion] += score * normalized_weight
            
            # Add the primary emotion with higher weight
            combined_scores[result.emotion] += result.confidence * normalized_weight
        
        # Find best emotion
        best_emotion = max(combined_scores, key=combined_scores.get)
        confidence = combined_scores[best_emotion]
        
        # Calculate combined intensity
        intensity = sum(result.intensity * weight for result, weight in results) / total_weight
        
        combined_result = EmotionResult(
            emotion=best_emotion,
            confidence=min(confidence, 1.0),
            intensity=min(intensity, 1.0),
            modality=EmotionModality.COMBINED,
            raw_scores=dict(combined_scores),
            context=context or {}
        )
        
        self._update_history(combined_result)
        return combined_result
    
    def _update_history(self, result: EmotionResult):
        """Update emotion history with smoothing"""
        with self._lock:
            # Check for emotion change
            if result.emotion != self.current_emotion:
                # Record duration of previous emotion
                if self.emotion_history:
                    self.emotion_history[-1].duration = time.time() - self.emotion_start_time
                
                self.current_emotion = result.emotion
                self.emotion_start_time = time.time()
            
            # Add to history
            history_entry = EmotionHistory(
                emotion=result.emotion,
                confidence=result.confidence,
                intensity=result.intensity,
                timestamp=result.timestamp
            )
            
            self.emotion_history.append(history_entry)
            
            avatar_logger.emotion(
                LogLevel.DEBUG, 
                f"Emotion detected: {result.emotion.value} (confidence: {result.confidence:.2f}, intensity: {result.intensity:.2f})",
                context={'modality': result.modality.value}
            )
    
    def get_smoothed_emotion(self, window_seconds: float = 5.0) -> Optional[EmotionResult]:
        """Get emotion smoothed over a time window"""
        if not self.emotion_history:
            return None
        
        current_time = time.time()
        cutoff_time = current_time - window_seconds
        
        with self._lock:
            # Get recent emotions within window
            recent_emotions = [
                entry for entry in self.emotion_history 
                if entry.timestamp >= cutoff_time
            ]
        
        if not recent_emotions:
            return None
        
        # Weight by recency and confidence
        emotion_weights = defaultdict(float)
        total_weight = 0
        
        for entry in recent_emotions:
            age = current_time - entry.timestamp
            recency_weight = math.exp(-age / window_seconds)  # Exponential decay
            weight = entry.confidence * recency_weight
            
            emotion_weights[entry.emotion] += weight
            total_weight += weight
        
        if total_weight == 0:
            return None
        
        # Normalize weights
        for emotion in emotion_weights:
            emotion_weights[emotion] /= total_weight
        
        # Find dominant emotion
        best_emotion = max(emotion_weights, key=emotion_weights.get)
        confidence = emotion_weights[best_emotion]
        
        # Calculate average intensity
        intensities = [entry.intensity for entry in recent_emotions if entry.emotion == best_emotion]
        avg_intensity = sum(intensities) / len(intensities) if intensities else 0.5
        
        return EmotionResult(
            emotion=best_emotion,
            confidence=confidence,
            intensity=avg_intensity,
            modality=EmotionModality.COMBINED,
            raw_scores=dict(emotion_weights)
        )
    
    def get_emotion_patterns(self) -> Dict[str, Any]:
        """Analyze emotion patterns from history"""
        if len(self.emotion_history) < 5:
            return {}
        
        with self._lock:
            emotions = [entry.emotion for entry in self.emotion_history]
            durations = [entry.duration for entry in self.emotion_history if entry.duration > 0]
        
        # Count emotion frequencies
        emotion_counts = defaultdict(int)
        for emotion in emotions:
            emotion_counts[emotion] += 1
        
        # Calculate statistics
        total_entries = len(emotions)
        most_common = max(emotion_counts, key=emotion_counts.get) if emotion_counts else EmotionType.NEUTRAL
        
        return {
            'total_detections': total_entries,
            'most_common_emotion': most_common.value,
            'emotion_distribution': {e.value: count/total_entries for e, count in emotion_counts.items()},
            'average_duration': sum(durations) / len(durations) if durations else 0,
            'emotion_changes': len([i for i in range(1, len(emotions)) if emotions[i] != emotions[i-1]])
        }
    
    def clear_history(self):
        """Clear emotion history"""
        with self._lock:
            self.emotion_history.clear()
            self.current_emotion = EmotionType.NEUTRAL
            self.emotion_start_time = time.time()
        
        avatar_logger.emotion(LogLevel.INFO, "Emotion history cleared")

# Global emotion detection engine
emotion_engine = EmotionDetectionEngine()

# Convenience functions
def detect_emotion_from_text(text: str, context: Optional[Dict[str, Any]] = None) -> EmotionResult:
    """Detect emotion from text"""
    return emotion_engine.detect_text_emotion(text, context)

def detect_emotion_from_voice(audio_data: Union[str, np.ndarray], context: Optional[Dict[str, Any]] = None) -> EmotionResult:
    """Detect emotion from voice"""
    return emotion_engine.detect_voice_emotion(audio_data, context)

def detect_emotion_combined(text: Optional[str] = None, audio_data: Optional[Union[str, np.ndarray]] = None, 
                          weights: Optional[Dict[str, float]] = None, context: Optional[Dict[str, Any]] = None) -> EmotionResult:
    """Detect emotion from multiple inputs"""
    return emotion_engine.detect_combined_emotion(text, audio_data, weights, context)

def get_current_emotion() -> Optional[EmotionResult]:
    """Get current smoothed emotion"""
    return emotion_engine.get_smoothed_emotion()

# Export main components
__all__ = [
    'EmotionDetectionEngine', 'EmotionType', 'EmotionModality', 'EmotionResult', 'EmotionHistory',
    'TextEmotionDetector', 'VoiceEmotionDetector', 'emotion_engine',
    'detect_emotion_from_text', 'detect_emotion_from_voice', 'detect_emotion_combined', 'get_current_emotion'
] 