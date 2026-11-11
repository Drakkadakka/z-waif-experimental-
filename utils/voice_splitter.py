import re
import logging
from typing import List

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def split_into_sentences(text: str) -> List[str]:
    """
    Split text into sentences for voice synthesis

    Args:
        text (str): The text to split

    Returns:
        List[str]: List of sentences
    """
    if not text:
        return []

    # Clean up the text
    text = text.strip()

    # Split on sentence endings
    sentences = re.split(r'(?<=[.!?])\s+', text)

    # Filter out empty sentences
    sentences = [s.strip() for s in sentences if s.strip()]

    # If we have very long sentences, try to split them further
    max_length = 200  # Maximum characters per sentence
    final_sentences = []

    for sentence in sentences:
        if len(sentence) > max_length:
            # Try to split long sentences at commas or semicolons
            parts = re.split(r'(?<=[,;])\s+', sentence)
            if len(parts) > 1:
                final_sentences.extend([p.strip() for p in parts if p.strip()])
            else:
                # If no good split points, keep as is
                final_sentences.append(sentence)
        else:
            final_sentences.append(sentence)

    logging.debug(f"Split text into {len(final_sentences)} sentences")
    return final_sentences

def split_into_sentences_with_timing(text: str, words_per_minute: int = 150) -> List[tuple]:
    """
    Split text into sentences with estimated timing

    Args:
        text (str): The text to split
        words_per_minute (int): Speaking rate for timing estimation

    Returns:
        List[tuple]: List of (sentence, estimated_seconds) tuples
    """
    sentences = split_into_sentences(text)
    result = []

    for sentence in sentences:
        # Estimate words (rough approximation)
        words = len(sentence.split())
        # Estimate speaking time in seconds
        estimated_seconds = (words / words_per_minute) * 60
        result.append((sentence, max(1.0, estimated_seconds)))  # Minimum 1 second

    return result

def get_sentence_boundaries(text: str) -> List[tuple]:
    """
    Get the start and end positions of sentences in text

    Args:
        text (str): The text to analyze

    Returns:
        List[tuple]: List of (start, end) position tuples
    """
    sentences = split_into_sentences(text)
    boundaries = []
    current_pos = 0

    for sentence in sentences:
        start = text.find(sentence, current_pos)
        if start != -1:
            end = start + len(sentence)
            boundaries.append((start, end))
            current_pos = end

    return boundaries

def split_at_word_boundaries(text: str, max_length: int = 100) -> List[str]:
    """
    Split text at word boundaries to fit within max_length

    Args:
        text (str): The text to split
        max_length (int): Maximum length per chunk

    Returns:
        List[str]: List of text chunks
    """
    if len(text) <= max_length:
        return [text]

    words = text.split()
    chunks = []
    current_chunk = ""

    for word in words:
        if len(current_chunk + " " + word) <= max_length:
            if current_chunk:
                current_chunk += " " + word
            else:
                current_chunk = word
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = word

    if current_chunk:
        chunks.append(current_chunk)

    return chunks

# Test function
if __name__ == "__main__":
    test_text = "Hello! How are you doing today? I hope you're having a wonderful morning. This is a very long sentence that should be split into multiple parts for better voice synthesis."

    print("Original text:")
    print(test_text)
    print("\nSplit sentences:")
    sentences = split_into_sentences(test_text)
    for i, sentence in enumerate(sentences, 1):
        print(f"{i}. {sentence}")

    print("\nWith timing:")
    timed_sentences = split_into_sentences_with_timing(test_text)
    for sentence, time in timed_sentences:
        print(".1f")
