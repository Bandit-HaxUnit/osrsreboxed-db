"""The wise monkeys' answer about the King's favourite dish, which the Wiki page lacks."""

import json

import config


def spoken(steps):
    return [
        (step.get("speaker", "Player"), step.get("text") or step.get("player"))
        for step in steps
        if step.get("type") == "line" or "player" in step
    ]


def test_the_favourite_dish_option_gives_the_recipe():
    """Recording 2004023, ticks 810-866: the last part of "What are you doing here?"."""
    dialogues = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    steps = dialogues["Recipe for Disaster/Freeing King Awowogei"]["variants"][
        "ape-atoll-talking-to-the-three-wise-monkeys"
    ]
    menu = next(step for step in steps if step.get("type") == "choice")
    branches = {option["text"]: option["steps"] for option in menu["options"]}
    dish = branches["Do you know anything about the King's favourite dish?"]
    assert all(step.get("type") != "missing" for step in dish)
    lines = spoken(dish)
    assert len(lines) == 14
    assert lines[0] == (
        "Mizaru",
        "How do you know about that - It's top secret information you know.",
    )
    # TSPS moves the quest on with this line.
    assert lines[-1][1].startswith(
        "Every monkey knows where to get hold of nuts and bananas"
    )
    assert spoken(branches["What are you doing here?"])[-14:] == lines
