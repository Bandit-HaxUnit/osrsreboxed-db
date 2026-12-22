"""Sheep Herder as live words it where the Wiki transcripts differ or have nothing: one
whole-quest RSProx capture of revision 243.
"""

import json

import config

HERDING = "herding-the-sheep-"
FEEDING = HERDING + "using-sheep-feed-on-sheep-inside-enclosure"


def variants(page):
    data = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )
    return data[page]["variants"]


def test_feeding_keeps_its_two_boxes_with_the_captured_first_one():
    steps = variants("Sheep Herder")[FEEDING]
    assert [step["text"] for step in steps] == [
        "You feed some poisoned sheep-food to the sheep. It happily eats it.",
        "You watch as the sheep collapses dead onto the floor.",
    ]
    # tsps answers the steps by id, so the reworded one keeps the Wiki step's.
    assert steps[0]["id"] == "UzH02E"


def test_a_prod_without_the_cattleprod_has_its_own_lines():
    records = variants("Sheep Herder")
    assert records[HERDING + "prod-sheep-without-the-cattleprod"] == [
        {"player": "I'm not prodding a sickly-looking sheep with my hands!"},
        {"player": "I'll need to wield an appropriate tool."},
    ]
    assert HERDING + "prod-sheep-when-not-wearing-suit" in records


def test_doctor_orbon_thanks_the_player_after_the_quest():
    records = variants("Doctor Orbon")
    assert records["standard-dialogue-after-sheep-herder"] == [
        {
            "npc": "Well hello again. I hear you managed to dispose of those sheep. Good work."
        }
    ]
    assert "standard-dialogue-before-song-of-the-elves" in records


def test_a_second_suit_is_accepted_once():
    again = "starting-out-talking-to-doctor-orbon-talking-to-doctor-orbon-again"
    offer = variants("Sheep Herder")[again][-1]["steps"][1]["options"][0]
    assert offer["text"] == "Okay, I'll take it."
    # The branch both conditions jump to starts with the player's line.
    assert [step["type"] for step in offer["steps"]] == ["condition", "condition"]
