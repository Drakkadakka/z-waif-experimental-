import re

# NOTE: The heavy emotion / transcription imports used by ``process_input`` are
# intentionally imported lazily inside that function. Importing this module at
# startup should never pull in torch/transformers, otherwise the Twitch,
# Discord and analytics threads pay the cost even when they only need
# ``clean_response``.
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Control characters (except tab/newline) that can corrupt logs or terminals.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Repeated-character spam such as "sooooooooooo gooooood".
_REPEATED_CHARS = re.compile(r"(.)\1{4,}")
# Bulk mentions that would ping whole servers/chats.
_MASS_MENTION = re.compile(r"@(everyone|here)\b", re.IGNORECASE)
# Dangerous URI schemes (e.g. in markdown/HTML links). The look-behind avoids
# matching inside a larger word and the look-ahead keeps ordinary prose such as
# "see the file: report" intact by requiring the colon to be immediately
# followed by URI-ish content rather than whitespace.
_DANGEROUS_SCHEMES = re.compile(r"(?<![A-Za-z0-9])(javascript|vbscript|data|file)\s*:(?!\s)", re.IGNORECASE)


def process_input(input_data):
    """Process text or audio input and return recognized emotion."""
    logging.info(f"Processing input data: {input_data}.")

    # Imported lazily so that heavy ML dependencies are only loaded on demand.
    from utils.emotion_recognizer import recognize_emotion_from_text, recognize_emotion_from_audio

    if input_data['type'] == 'text':
        # For text input
        emotion = recognize_emotion_from_text(input_data['content'])
        return input_data['content'], emotion
    elif input_data['type'] == 'audio':
        # For audio input
        transcribed_text, emotion = recognize_emotion_from_audio(input_data['file'])
        return transcribed_text, emotion
    return None, None


def filter_content(text: str) -> str:
    """Remove unsafe / spammy content from a piece of text.

    This is intentionally conservative: it strips control characters,
    dangerous URI schemes, bulk mentions and repeated-character spam, but
    leaves normal punctuation, emoji and roleplay markup untouched.
    """

    if not text:
        return text

    text = _CONTROL_CHARS.sub("", text)
    text = _DANGEROUS_SCHEMES.sub("", text)
    text = _MASS_MENTION.sub("", text)
    text = _REPEATED_CHARS.sub(r"\1\1\1", text)
    return text


def clean_response(response: str) -> str:
    """Clean and format AI response for chat platforms.

    Keeps the original behaviour (whitespace collapse + 500 char truncation)
    and layers the content filter on top.
    """
    logging.info("Cleaning response.")

    if not response:
        return ""

    response = ' '.join(response.split())
    response = filter_content(response)

    # Truncate if too long (Twitch has a 500 char limit)
    if len(response) > 500:
        response = response[:497] + "..."

    return response
