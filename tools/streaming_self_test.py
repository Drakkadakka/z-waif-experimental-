#!/usr/bin/env python3
"""
Simple self-test to validate both Oobabooga and Ollama streaming paths.

Usage:
  python tools/streaming_self_test.py

It will attempt a short streaming call against the configured backend, then
force-test the alternate backend if available.
"""
import os
import json
from dotenv import load_dotenv

load_dotenv()

def _print_header(title: str):
    print("\n" + "=" * 64)
    print(title)
    print("=" * 64)

def test_oobabooga_stream():
    try:
        from API import oobaooga_api
        request = {
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Say one short sentence about the sky."}
            ],
            "mode": "chat",
            "truncation_length": 2048,
            "max_tokens": 64,
            "stop": ["\n\n"]
        }
        chunks = []
        for event in oobaooga_api.api_stream(request):
            try:
                payload = json.loads(event)
                piece = payload['choices'][0]['delta'].get('content', '')
                if piece:
                    chunks.append(piece)
                    print(piece, end='', flush=True)
            except Exception:
                continue
        print()
        return len("".join(chunks)) > 0
    except Exception as e:
        print(f"Oobabooga streaming test failed: {e}")
        return False

def test_ollama_stream():
    try:
        from API import ollama_api
        messages = [
            {"role": "system", "content": "You are a helpful assistant."},
            {"role": "user", "content": "Say one short sentence about the ocean."}
        ]
        chunks = []
        for event in ollama_api.api_stream(history=messages, temp_level=0, stop=["\n\n"], max_tokens=64):
            try:
                piece = event['message'].get('content', '')
                if piece:
                    chunks.append(piece)
                    print(piece, end='', flush=True)
            except Exception:
                continue
        print()
        return len("".join(chunks)) > 0
    except Exception as e:
        print(f"Ollama streaming test failed: {e}")
        return False

def main():
    _print_header("Streaming Self-Test")

    want_backend = os.environ.get("API_TYPE", "Oobabooga")
    print(f"Configured default backend: {want_backend}")

    _print_header("Testing Oobabooga streaming")
    ok_ooba = test_oobabooga_stream()
    print(f"Oobabooga streaming: {'OK' if ok_ooba else 'FAILED'}")

    _print_header("Testing Ollama streaming")
    ok_ollama = test_ollama_stream()
    print(f"Ollama streaming: {'OK' if ok_ollama else 'FAILED'}")

    _print_header("Summary")
    print(json.dumps({"oobabooga": ok_ooba, "ollama": ok_ollama}, indent=2))

if __name__ == "__main__":
    main()


