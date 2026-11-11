import requests
import os
from typing import Iterable
from dotenv import load_dotenv

load_dotenv()

HOST = os.environ.get("HOST_PORT", "127.0.0.1:5000")
URI = f'http://{HOST}/v1/chat/completions'
URL_MODEL = f'http://{HOST}/v1/engines/'

headers = {
    "Content-Type": "application/json"
}

# Send using the non-streaming API
def api_standard(request):
    """Send a request to Oobabooga API and return the response"""

    try:
        response = requests.post(URI, headers=headers, json=request, verify=False, timeout=60)

        if response.status_code == 200:
            received_message = response.json()['choices'][0]['message']['content']
            return received_message
        else:
            print(f"Oobabooga API error: {response.status_code} - {response.text}")
            return "Error: Unable to get response from Oobabooga API"

    except requests.exceptions.RequestException as e:
        print(f"Oobabooga API connection error: {e}")
        return "Error: Unable to connect to Oobabooga API"
    except KeyError as e:
        print(f"Oobabooga API response format error: {e}")
        return "Error: Invalid response format from Oobabooga API"
    except Exception as e:
        print(f"Oobabooga API unexpected error: {e}")
        return "Error: Unexpected error with Oobabooga API"


def api_stream(request) -> Iterable[str]:
    """Send a streaming request to Oobabooga API and yield chunks.

    Returns an iterator over SSE-like events' data payloads (already text chunks).
    """
    try:
        payload = {**request, "stream": True}
        # Reduce initial latency by requesting smaller chunks
        if 'truncation_length' in payload:
            payload['truncation_length'] = max(512, int(payload['truncation_length'] * 0.5))
        resp = requests.post(URI, headers=headers, json=payload, verify=False, stream=True, timeout=300)
        resp.raise_for_status()

        # Oobabooga streams Server-Sent Events (SSE) with lines starting with 'data:'
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            if line.startswith(':'):
                # comment/keepalive
                continue
            if line.startswith('data:'):
                yield line[len('data:'):].strip()
    except requests.exceptions.RequestException as e:
        print(f"Oobabooga streaming error: {e}")
        return
