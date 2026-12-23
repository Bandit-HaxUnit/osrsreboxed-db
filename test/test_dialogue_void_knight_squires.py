"""The Void Knight outpost squires 1759 and 1761 are in the NPC index (RSProx revision 237, ticks 32 and 326)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPOST = "standard-dialogue-void-knight-outpost"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def test_the_two_unlisted_outpost_squires_play_the_outposts_talk():
    index = load("docs/npc-dialogue-index.json")
    for npc_id in ("1759", "1761"):
        assert index[npc_id] == [
            {"page": "Transcript:Squire (Void Knights)", "variants": [OUTPOST]}
        ], npc_id
    assert OUTPOST in load("docs/npc-dialogues.json")["Squire (Void Knights)"]["variants"]


def test_the_squires_the_wiki_lists_keep_their_pages():
    index = load("docs/npc-dialogue-index.json")
    for npc_id in ("1760", "1762", "1769", "1770"):
        assert [entry["page"] for entry in index[npc_id]] == ["Transcript:Squire (Void Knights)"], npc_id
    for npc_id, shop in (
        ("1764", "banker"),
        ("1765", "ranged shop"),
        ("1766", "smith"),
        ("1767", "magic shop"),
        ("1768", "general store"),
    ):
        assert [entry["page"] for entry in index[npc_id]] == [
            f"Transcript:Squire (Void Knights {shop})"
        ], npc_id


def option_texts(steps):
    return [option["text"] for step in steps if step.get("type") == "choice" for option in step["options"]]


def test_the_outposts_menu_has_the_commendation_question_where_the_recording_has_it():
    steps = load("docs/npc-dialogues.json")["Squire (Void Knights)"]["variants"][OUTPOST]
    assert option_texts(steps) == [
        "Who are you?",
        "What is this place?",
        "Can you exchange my Commendation points for training?",
        "I'm fine thanks.",
    ]
    exchange = next(
        option
        for step in steps
        if step.get("type") == "choice"
        for option in step["options"]
        if option["text"].startswith("Can you exchange")
    )
    assert [list(line) for line in exchange["steps"]] == [["npc"], ["player"]]
    assert exchange["steps"][0]["npc"].startswith("Sorry, you'll need to speak to one of the Knights")
    # No capture shows the squires' "What is this place?" menu; its own questions stay and the copy is not nested there.
    place = next(
        option
        for step in steps
        if step.get("type") == "choice"
        for option in step["options"]
        if option["text"] == "What is this place?"
    )
    nested = [text for step in place["steps"] if step.get("type") == "choice" for text in option_texts([step])]
    assert nested == ["What invaders?", "How can I help?", "Good luck with that."]