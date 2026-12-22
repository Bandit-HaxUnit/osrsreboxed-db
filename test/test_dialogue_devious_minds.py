"""Devious Minds as live words it where the Wiki transcript has nothing: one whole-quest
RSProx capture of revision 243.
"""

import json

import config

VARIANT = "investigating-the-surprise-talking-to-the-high-priest-again"


def test_the_high_priest_sends_a_player_who_has_not_reported_on_to_sir_tiffy():
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    steps = data["Devious Minds"]["variants"][VARIANT]
    assert [step.get("text") or step["player"] for step in steps] == [
        "Adventurer, have you spoken to Sir Tiffy Cashien?",
        "Not yet.",
        "You'll find him in Falador Park. Please hurry.",
    ]
    index = json.loads(
        (config.DOCS_PATH / "npc-dialogue-index.json").read_text(encoding="utf-8")
    )
    pages = {entry["page"]: entry["variants"] for entry in index["4062"]}
    assert VARIANT in pages["Transcript:Devious Minds"]
