"""Ratcatchers as live words it where the Wiki transcript differs: two whole-quest RSProx
captures of revision 243, one with the cat following and one with it in the backpack.
"""

import json

import config

PAGE = "Ratcatchers"
SISTERS = "grimesquit-phingspet-after-speaking-with-gertrude"
JACK = "hooknosed-jack-receiving-jack-s-task"


def variants():
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    return data[PAGE]["variants"]


def nodes(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from nodes(value)
    elif isinstance(node, list):
        for item in node:
            yield from nodes(item)


def condition(variant, text):
    return next(
        node
        for node in nodes(variants()[variant])
        if node.get("type") == "condition" and node.get("text") == text
    )


def test_the_sisters_sniff_the_cat_or_the_bag():
    following = condition(SISTERS, "If the player's cat is following them:")
    carried = condition(SISTERS, "If the player's cat is in their inventory:")
    assert following["steps"][0]["text"].startswith("The sisters pick up your cat")
    assert [step["text"] for step in carried["steps"]] == [
        "The sisters walk over and take a powerful whiff of your bag.",
        "There's a cat in there alright!",
    ]


def test_phingspet_answers_her_sister():
    lines = [node for node in nodes(variants()) if node.get("speaker") == "Phingspet"]
    spoken = {node["text"] for node in lines}
    assert {"Nope!", "Rubbish!", "I will absolutely not be doing that."} <= spoken
    players = {node["player"] for node in nodes(variants()) if "player" in node}
    assert not {"Nope!", "Rubbish!", "I will absolutely not be doing that."} & players


def test_jack_takes_the_ingredients_at_once():
    branch = condition(
        JACK,
        "If the player has a vial, kwuarm, and red spiders' eggs in their inventory:",
    )
    assert any(
        node.get("text", "").startswith("You hand Jack the ingredients")
        for node in nodes(branch)
    )


def test_the_guard_whistles():
    spoken = {
        node.get("text")
        for node in nodes(variants()["jimmy-dazzler-s-task-at-the-manor-guards"])
    }
    assert "*Whistles*" in spoken
