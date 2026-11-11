# Ensure Flask is installed in your environment
# Run the following command in your terminal:
# pip install Flask

import sqlite3
import time
import json
from textblob import TextBlob  # For sentiment analysis
import random  # For dynamic personality shaping
from transformers import pipeline  # Import the transformers library
from flask import Flask, request, jsonify

class ChatLearner:
    def __init__(self, db_name='chat_learner.db'):
        # Connect to the SQLite database (or create it if it doesn't exist)
        self.connection = sqlite3.connect(db_name)
        self.cursor = self.connection.cursor()
        
        # Create tables for messages, personality templates, emotional states, and user profiles
        self.create_tables()
        self.prune_old_messages()  # Clean up old messages on initialization
        
        # Initialize the emotion recognition model
        self.emotion_recognizer = pipeline("text-classification", model="bhadresh-savani/bert-base-uncased-emotion")
        self.supported_personalities = ['Friendly', 'Formal', 'Empathetic', 'Playful', 'Concise', 'Encouraging', 'Analytical']

    def create_tables(self):
        """Create necessary tables in the database."""
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                sentiment REAL NOT NULL,
                timestamp INTEGER NOT NULL,
                user_id TEXT NOT NULL,
                context TEXT
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS personality_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                template TEXT NOT NULL
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS emotional_states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER NOT NULL,
                emotion TEXT NOT NULL,
                FOREIGN KEY (message_id) REFERENCES messages (id)
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                user_id TEXT PRIMARY KEY,
                personality TEXT,
                preferences TEXT
            )
        ''')
        
        self.connection.commit()

    def learn_from_message(self, message_data):
        """
        Learn from a new message by storing it and its associated sentiment.
        
        Args:
            message_data (dict): A dictionary containing 'message', 'sentiment', 'emotion', 'user_id', and 'context'.
        """
        message = message_data.get('message')
        sentiment = message_data.get('sentiment')
        emotion = message_data.get('emotion')
        user_id = message_data.get('user_id')
        context = message_data.get('context', '')  # Optional context field
        timestamp = int(time.time())

        if message and sentiment is not None:
            try:
                self.cursor.execute('''
                    INSERT INTO messages (message, sentiment, timestamp, user_id, context) VALUES (?, ?, ?, ?, ?)
                ''', (message, sentiment, timestamp, user_id, context))
                message_id = self.cursor.lastrowid
                
                if emotion:
                    self.cursor.execute('''
                        INSERT INTO emotional_states (message_id, emotion) VALUES (?, ?)
                    ''', (message_id, emotion))
                self.connection.commit()

                # Auto-trigger personality update after enough new samples
                try:
                    # Every 25 messages per user triggers an update
                    self.cursor.execute('SELECT COUNT(1) FROM messages WHERE user_id = ?', (user_id,))
                    count = self.cursor.fetchone()[0]
                    if count % 25 == 0:
                        self.update_personality_from_history(user_id)
                except Exception:
                    pass
                # Periodic experience-based summarization
                try:
                    from utils import settings as _settings
                    if getattr(_settings, 'experience_summarization_enabled', True):
                        interval = getattr(_settings, 'experience_summary_interval', 50)
                        if count % max(1, int(interval)) == 0:
                            self.cursor.execute('''
                                SELECT message FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT ?
                            ''', (user_id, min(100, interval * 2)))
                            recent_msgs = [row[0] for row in self.cursor.fetchall()]
                            if recent_msgs:
                                summary_blob = " | ".join(recent_msgs[:100])
                                prefs = self._get_preferences(user_id)
                                prefs['experience_summary'] = summary_blob[:4000]
                                self._save_preferences(user_id, prefs)
                except Exception:
                    pass
                print(f"Learned message: '{message}' with sentiment: {sentiment} and emotion: {emotion} from user: {user_id}")
            except Exception as e:
                print(f"Error learning message: {e}")

    def analyze_sentiment(self, message):
        """Analyze the sentiment of a given message."""
        analysis = TextBlob(message)
        return analysis.sentiment.polarity  # Returns a value between -1 (negative) and 1 (positive)

    def recognize_emotion(self, message):
        """Recognize emotion from the message using a pre-trained model."""
        # Use the emotion recognition model to predict the emotion
        predictions = self.emotion_recognizer(message)
        # Extract the emotion with the highest score
        emotion = max(predictions, key=lambda x: x['score'])
        return emotion['label']  # Return the predicted emotion label

    def generate_personalized_response(self, user_id, message):
        """Generate a personalized response based on user profile and message context."""
        profile = self.get_user_profile(user_id)

        # If no profile yet, infer one from history
        if not profile or not profile[0]:
            self.update_personality_from_history(user_id)
            profile = self.get_user_profile(user_id)

        personality = profile[0] if profile else None

        # Tailor response by personality style
        if personality == 'Friendly':
            return f"{message} 😊 How can I help you further?"
        if personality == 'Formal':
            return f"{message} How may I assist you today?"
        if personality == 'Empathetic':
            return f"I hear you. {message} If you'd like, we can work through this together."
        if personality == 'Playful':
            return f"{message} 😄 That’s interesting! Wanna explore a fun angle?"
        if personality == 'Concise':
            return f"{message} — Let me keep it brief and to the point."
        if personality == 'Encouraging':
            return f"{message} You’ve got this! 💪 I can help with next steps."
        if personality == 'Analytical':
            return f"{message} Let’s break this down logically and outline options."

        # Fallback
        return message

    def dynamic_personality_shaping(self, user_id, feedback):
        """Adjust the user's personality based on feedback and recent history."""
        self.update_personality_from_history(user_id, feedback=feedback)

    def update_user_profile(self, user_id, personality=None, preferences=None):
        """Update the user profile with new personality or preferences."""
        try:
            self.cursor.execute('''
                INSERT INTO user_profiles (user_id, personality, preferences) VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET personality = ?, preferences = ?
            ''', (user_id, personality, preferences, personality, preferences))
            self.connection.commit()
            print(f"User profile for {user_id} updated.")
        except Exception as e:
            print(f"Error updating user profile: {e}")

    def get_user_profile(self, user_id):
        """Retrieve a user profile by user ID."""
        self.cursor.execute('SELECT personality, preferences FROM user_profiles WHERE user_id = ?', (user_id,))
        return self.cursor.fetchone()

    # ----- Personality shaping helpers -----
    def _default_personality_weights(self):
        base = {p: 1.0 for p in self.supported_personalities}
        base['Friendly'] = 1.25
        return base

    def _get_preferences(self, user_id):
        row = self.get_user_profile(user_id)
        if not row or not row[1]:
            return {"weights": self._default_personality_weights(), "last_update": int(time.time())}
        try:
            parsed = json.loads(row[1])
            weights = parsed.get('weights', {})
            for p in self.supported_personalities:
                if p not in weights:
                    weights[p] = 1.0
            parsed['weights'] = weights
            return parsed
        except Exception:
            return {"weights": self._default_personality_weights(), "last_update": int(time.time())}

    def _save_preferences(self, user_id, prefs, personality=None):
        try:
            prefs['last_update'] = int(time.time())
            self.update_user_profile(user_id, personality=personality, preferences=json.dumps(prefs))
        except Exception as e:
            print(f"Error saving preferences for {user_id}: {e}")

    def _get_recent_user_messages(self, user_id, limit=25):
        try:
            self.cursor.execute('''
                SELECT m.id, m.sentiment, COALESCE(e.emotion, '') as emotion
                FROM messages m
                LEFT JOIN emotional_states e ON e.message_id = m.id
                WHERE m.user_id = ?
                ORDER BY m.id DESC
                LIMIT ?
            ''', (user_id, limit))
            return self.cursor.fetchall()
        except Exception as e:
            print(f"Error loading recent messages: {e}")
            return []

    def _apply_feedback_delta(self, weights, feedback):
        if not feedback:
            return
        fb = feedback.strip().lower()
        if fb in ('positive', 'like', 'good', 'great', 'helpful'):
            weights['Friendly'] += 0.25
            weights['Encouraging'] += 0.2
            weights['Playful'] += 0.1
        elif fb in ('negative', 'dislike', 'bad', 'confusing'):
            weights['Formal'] += 0.2
            weights['Concise'] += 0.2
            weights['Analytical'] += 0.1
        elif fb in ('support', 'comfort', 'sad'):
            weights['Empathetic'] += 0.3
        elif fb in ('fun', 'joke', 'playful'):
            weights['Playful'] += 0.3

    def update_personality_from_history(self, user_id, feedback=None):
        prefs = self._get_preferences(user_id)
        weights = prefs.get('weights', self._default_personality_weights())

        # Decay slightly to allow movement over time
        for k in list(weights.keys()):
            weights[k] *= 0.98

        # Aggregate recent signals
        recent = self._get_recent_user_messages(user_id, limit=25)
        for _, sentiment, emotion in recent:
            try:
                if sentiment is not None:
                    if sentiment > 0.25:
                        weights['Friendly'] += 0.10
                        weights['Playful'] += 0.05
                        weights['Encouraging'] += 0.10
                    elif sentiment < -0.25:
                        weights['Empathetic'] += 0.15
                        weights['Formal'] += 0.05
                        weights['Concise'] += 0.05
                    else:
                        weights['Analytical'] += 0.05
                        weights['Concise'] += 0.05

                el = (emotion or '').strip().lower()
                if el:
                    if el in ('joy', 'love'):
                        weights['Friendly'] += 0.10
                        weights['Playful'] += 0.10
                    elif el in ('sadness', 'grief'):
                        weights['Empathetic'] += 0.20
                    elif el in ('anger', 'annoyance'):
                        weights['Formal'] += 0.10
                        weights['Concise'] += 0.10
                        weights['Analytical'] += 0.10
                    elif el in ('fear', 'anxiety'):
                        weights['Empathetic'] += 0.10
                        weights['Encouraging'] += 0.10
                    elif el in ('surprise',):
                        weights['Playful'] += 0.10
                    elif el in ('neutral',):
                        weights['Analytical'] += 0.05
            except Exception:
                continue

        # Apply feedback deltas
        self._apply_feedback_delta(weights, feedback)

        # Small random jitter to avoid deadlocks in ties
        for k in list(weights.keys()):
            weights[k] += random.uniform(-0.02, 0.02)

        # Normalize weights to sum to 1.0
        total = sum(max(v, 0.0) for v in weights.values()) or 1.0
        for k in list(weights.keys()):
            v = max(weights[k], 0.0)
            weights[k] = v / total

        # Choose primary personality (break ties by weighted random)
        max_val = max(weights.values())
        candidates = [k for k, v in weights.items() if abs(v - max_val) < 1e-6]
        if len(candidates) == 1:
            primary = candidates[0]
        else:
            primary = random.choice(candidates)

        # Save back
        prefs['weights'] = weights
        self._save_preferences(user_id, prefs, personality=primary)

    def prune_old_messages(self):
        """Remove messages and emotional states older than 365 days."""
        one_year_ago = int(time.time()) - (365 * 24 * 60 * 60)

        self.cursor.execute('''
            DELETE FROM emotional_states
            WHERE message_id IN (
                SELECT id FROM messages WHERE timestamp < ?
            )
        ''', (one_year_ago,))

        self.cursor.execute('DELETE FROM messages WHERE timestamp < ?', (one_year_ago,))
        self.connection.commit()
        print("Pruned messages and emotional states older than 365 days.")

    def close(self):
        """Close the database connection."""
        self.connection.close()

# API Support Skeleton
app = Flask(__name__)
learner = ChatLearner()

@app.route('/learn', methods=['POST'])
def learn():
    data = request.json
    learner.learn_from_message(data)
    return jsonify({"status": "success", "message": "Message learned."})

@app.route('/generate_response', methods=['POST'])
def generate_response():
    data = request.json
    user_id = data.get('user_id')
    message = data.get('message')
    response = learner.generate_personalized_response(user_id, message)
    return jsonify({"response": response})

@app.route('/user_profile/<user_id>', methods=['GET'])
def user_profile(user_id):
    profile = learner.get_user_profile(user_id)
    return jsonify({"profile": profile})

@app.route('/feedback', methods=['POST'])
def feedback():
    data = request.json
    user_id = data.get('user_id')
    feedback = data.get('feedback')
    learner.dynamic_personality_shaping(user_id, feedback)
    return jsonify({"status": "success", "message": "Personality updated based on feedback."})

if __name__ == "__main__":
    app.run(debug=True)