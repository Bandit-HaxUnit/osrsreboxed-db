"""Dr Harlow's one-time talk after Vampyre Slayer (Transcript:Dr Harlow 15432423; tsps #8072)."""

import json

import config


def test_single_time_dialogue_after_vampyre_slayer_is_exported():
    path = config.ROOT_PATH / "docs/npc-dialogues.json"
    variant = json.loads(path.read_text(encoding="utf-8"))["Dr Harlow"]["variants"][
        "single-time-dialogue-after-vampyre-slayer"
    ]
    assert variant[0]["text"] == "Yoush back! Killed that vampyre yet?"
    assert len(variant) >= 6
