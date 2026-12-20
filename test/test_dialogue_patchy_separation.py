"""Patchy's item-separation conversation as live sends it (RSProx revision 231, recording 3030)."""

import json
from pathlib import Path

import config
from scripts.dialogues.update import apply_capture_lines

ROOT = Path(__file__).resolve().parents[1]
PROMPT = "You want me te separate these two for ye?"
FAREWELL = "Fair enough. See you around!"
NO_COINS = (
    "I charge 600 coins te separate items, so if you don't have it"
    " you'll have to come back later!"
)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_using_a_sewn_item_asks_to_separate_with_yes_and_no():
    patchy = load(ROOT / "docs/npc-dialogues.json")["Patchy"]
    # Talk-to still opens the standard conversation; the new one is item-use only.
    assert patchy["default"] == "standard-dialogue"
    steps = patchy["variants"]["using-a-sewn-item-on-him"]
    assert steps[0] == {"npc": PROMPT}
    choice = steps[1]
    assert choice["type"] == "choice"
    yes, no = choice["options"]
    assert yes["text"] == "Yes"
    assert yes["steps"][0] == {"player": "Yes."}
    # 'Yes.' branches on the 600-coin fee (recording 3030, ticks 9511-9514 and 9602-9606).
    paid, short = yes["steps"][1:]
    assert paid["type"] == short["type"] == "condition"
    assert "has 600 coins" in paid["text"]
    give, receive, end = paid["steps"]
    assert end == {"type": "end"}
    assert (give["action"], give["text"]) == ("give", "600 coins")
    assert receive["action"] == "receive"
    assert "does not have 600 coins" in short["text"]
    assert short["steps"] == [{"npc": NO_COINS}]
    assert no["text"] == "No"
    assert no["steps"] == [{"player": "No."}, {"npc": FAREWELL}]


def test_the_capture_source_still_applies_to_the_cached_revision():
    sources = load(config.DATA_PATH / "dialogues" / "capture-sources.json")
    page = load(config.DATA_PATH / "dialogues" / "wiki-pages.json")["Transcript:Patchy"]
    assert PROMPT not in page["wikitext"]
    raw = apply_capture_lines(
        "Patchy", page["wikitext"], sources["Patchy"], page["revision"]
    )
    assert PROMPT in raw
    # Inserted ahead of the historical section, which stays as cached.
    assert raw.index(PROMPT) < raw.index("==Historical dialogue==")
