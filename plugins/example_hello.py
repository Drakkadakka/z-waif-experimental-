"""A minimal Z-Waif plugin example (drop-in).

Copy this file's pattern for your own plugin: declare metadata + permissions and
implement ``register(context)``. See `docs/PLUGIN_DEVELOPMENT.md`.
"""

PLUGIN_VERSION = "1.0.0"
PLUGIN_DESCRIPTION = "Greets new chatter topics with a small reaction set."
PERMISSIONS = []  # add "user_data" if you need profiles/memories/analytics


def register(context):
    from utils.reaction_sets import REACTION_TEXT, Reaction, ReactionRule, ReactionSet

    context.reactions.add_set(ReactionSet(
        id="example_hello", name="Example Hello",
        description="Says hi when someone greets.",
        rules=[ReactionRule(
            id="greet", keywords=["hello", "hi z-waif", "hey"],
            reactions=[Reaction(REACTION_TEXT, "👋")],
            cooldown_seconds=30,
        )],
    ), persist=False)
