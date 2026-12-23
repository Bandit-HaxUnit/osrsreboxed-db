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