"""Example custom LLM provider.

Run:  python examples/plugins/example_llm_backend.py

Registers an "echo" provider as the first backend in the LLM chain, then
generates through the manager (which would otherwise hit Oobabooga / local GPU).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.llm_provider import BaseLLMProvider, get_llm_manager


class EchoProvider(BaseLLMProvider):
    name = "echo"

    def available(self) -> bool:
        return True

    def health(self) -> bool:
        return True

    def generate(self, messages, **params) -> str:
        last_user = next((m["content"] for m in reversed(messages) if m.get("role") == "user"), "")
        return "echo: {0}".format(last_user)


def main() -> None:
    manager = get_llm_manager()
    manager.providers.insert(0, EchoProvider())
    print(manager.generate([{"role": "user", "content": "hello there"}]))
    print("Last provider used:", manager.last_provider)


if __name__ == "__main__":
    main()
