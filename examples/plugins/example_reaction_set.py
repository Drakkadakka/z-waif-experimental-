"""Example custom reaction set.

Run:  python examples/plugins/example_reaction_set.py

Adds a "night owl" set that reacts to late-night messages.
"""

import os
import sys

try:  # make emoji print on Windows consoles
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.reaction_sets import (
    REACTION_HOME,
    REACTION_TEXT,
    Reaction,
    ReactionManager,
    ReactionRule,
    ReactionSet,
)


def main() -> None:
    manager = ReactionManager()
    manager.add_set(ReactionSet(
        id="night_owl", name="Night Owl",
        rules=[
            ReactionRule(
                id="late",
                keywords=["can't sleep", "cant sleep", "late night", "insomnia"],
                reactions=[Reaction(REACTION_TEXT, "🌙"), Reaction(REACTION_HOME, "sleep")],
                cooldown_seconds=300,
            ),
        ],
    ), persist=False)

    fired = manager.resolve("neutral", text="I can't sleep", source="discord")
    for item in fired:
        print("{0}: {1} (rule {2})".format(item.reaction.type, item.reaction.value, item.rule_id))


if __name__ == "__main__":
    main()
