import os
import sys
import time

# Ensure the project root is in PYTHONPATH for imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if project_root not in sys.path:
    sys.path.append(project_root)

# Set environment variables to use Ollama for both text and visual APIs
os.environ["API_TYPE"] = "OLLAMA"
os.environ["API_TYPE_VISUAL"] = "OLLAMA"

# Optional: set Ollama model names if you have specific ones
# os.environ["ZW_OLLAMA_MODEL"] = "llama2"
# os.environ["ZW_OLLAMA_MODEL_VISUAL"] = "llava"

# Import the API module after setting env vars
from API import Oogabooga_Api_Support as api

def test_send_receive():
    """Test basic text send/receive with Ollama."""
    print("=== Testing text generation (Ollama) ===")
    user_input = "Hello, how are you?"
    api.send_via_oogabooga(user_input)
    response = api.receive_via_oogabooga()
    print("Response:", response)
    print("-" * 40)

def test_view_image():
    """Test image description using the Ollama visual API."""
    print("=== Testing image description (Ollama visual) ===")
    # The view_image function expects a transcript string; we can pass an empty string or a custom prompt.
    transcript = ""  # No direct talk transcript
    try:
        description = api.view_image(transcript)
        print("Image description:", description)
    except Exception as e:
        print("Error during view_image:", e)
    print("-" * 40)

def test_view_image_streaming():
    """Test streaming image description (Ollama visual streaming)."""
    print("=== Testing streaming image description (Ollama visual) ===")
    transcript = ""  # No direct talk transcript
    try:
        description = api.view_image_streaming(transcript)
        print("Streaming image description:", description)
    except Exception as e:
        print("Error during view_image_streaming:", e)
    print("-" * 40)

if __name__ == "__main__":
    # Run the tests sequentially
    test_send_receive()
    # Small pause to let the model settle (optional)
    time.sleep(1)
    test_view_image()
    time.sleep(1)
    test_view_image_streaming()