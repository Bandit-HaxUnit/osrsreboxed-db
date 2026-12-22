"""Alec Kincade answers "Tell me about the guild." in each of his Dragon Slayer II menus.

The quest transcript marks the option `quest=No` and leaves its lines to Transcript:Alec Kincade.
"""

import json

import config

ALEC = "starting-out-talking-to-alec-kincade"
STATES = {
    "If the player does not have the requirements for Dragon Slayer II:",
    "If the player has the requirements but has not started Dragon Slayer II:",
    "If the player has started Dragon Slayer II:",
    "Prior to the release of Dragon Slayer II:",
    "If the player has completed Dragon Slayer II:",
}


def page(name):
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    return data[name]


def guild(variant):
    """The option's steps, with calls to shared branches played in place."""
    record = page("Dragon Slayer II")

    def play(steps):
        for step in steps:
            if step.get("type") == "call":
                yield from play(record["branches"][step["branch"]])
            else:
                yield {**step, "steps": list(play(step.get("steps", [])))}

    menu = next(s for s in record["variants"][variant] if s.get("type") == "choice")
    option = menu["options"][0]
    assert option["text"].casefold() == "tell me about the guild."
    return list(play(option["steps"]))


def test_the_start_menu_has_the_current_lines_and_the_quest_offer():
    steps = guild(ALEC)
    assert steps[0] == {"player": "Tell me about the guild.", "steps": []}
    assert steps[1]["speaker"] == "Alec Kincade"
    assert steps[1]["speaker_ids"] == [7950]
    offer = next(
        s
        for s in steps
        if s.get("text") == "If the player has not started Dragon Slayer II:"
    )
    yes, no = offer["steps"][-1]["options"]
    assert yes["hook"] == "quest:dragon-slayer-ii:start"
    assert "hook" not in no


def test_the_later_menus_answer_every_quest_state():
    for variant in (ALEC + "-talking-to-alec-again", "finishing-up"):
        steps = guild(variant)
        worthy = steps.index({"player": "Am I worthy?", "steps": []})
        answers = {s["text"]: s["steps"][0]["text"] for s in steps[worthy + 1 :]}
        assert answers.keys() == STATES
        assert answers["If the player has started Dragon Slayer II:"].startswith(
            "Not yet. However, you are on the right path."
        )
        assert answers["If the player has completed Dragon Slayer II:"].startswith(
            "Absolutely."
        )
