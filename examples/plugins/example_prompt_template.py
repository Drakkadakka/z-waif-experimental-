"""Example prompt template.

Run:  python examples/plugins/example_prompt_template.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.prompt_builder import PromptBuilder, PromptSection, PromptTemplate


def main() -> None:
    builder = PromptBuilder()
    builder.register_template(PromptTemplate(
        id="short_and_sweet", name="Short & Sweet",
        description="Minimal template for very short replies.",
        sections=[
            PromptSection("persona", "{persona}", priority=90),
            PromptSection("hint", "Reply in one short sentence.", priority=80),
            PromptSection("user", "User: {message}\nAssistant:", priority=100),
        ],
    ), persist=False)

    built = builder.build("short_and_sweet", {"persona": "You are Z-Waif.", "message": "hi!"})
    print("Tokens:", built.tokens, "Included:", built.included)
    print("---")
    print(built.text)


if __name__ == "__main__":
    main()
