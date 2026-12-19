"""Druidic Ritual: Sanfew's menu as live sends it.

RSProx recordings 241/911662 (tick 2633), 242/911950 (tick 499), 242/911956 (tick 1718)
and 242/912075 (tick 13575) offer "Where can I find this cauldron?|Ok, I'll do that then.";
the transcript's option reads "Ok, I'll go do that then.".
"""

import json

import config


def sanfew_menu():
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    menus = []

    def walk(node):
        if isinstance(node, dict):
            options = node.get("options")
            if node.get("type") == "choice" and isinstance(options, list):
                texts = [option.get("text") for option in options]
                if "Where can I find this cauldron?" in texts:
                    menus.append(options)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data["Druidic Ritual"])
    return menus


def test_sanfew_option_reads_as_recorded():
    record = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )["Druidic Ritual"]
    menus = sanfew_menu()
    assert menus
    for options in menus:
        assert [option["text"] for option in options] == [
            "Where can I find this cauldron?",
            "Ok, I'll do that then.",
        ]
        first = options[1]["steps"][0]
        if first.get("type") == "jump":
            # A repeated menu shares the branch the first one built.
            first = record["branches"][first["steps"][0]["branch"]][0]
        assert first == {"player": "Ok, I'll do that then."}


def test_transcript_wording_is_gone():
    text = (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    assert "Ok, I'll go do that then." not in text
