"""The Keldagrim company secretaries' own pages, and The Garden of Death's two notes."""

import json

import pytest

import config

COMPANIES = (
    "Purple Pewter",
    "Yellow Fortune",
    "Blue Opal",
    "Green Gemstone",
    "White Chisel",
    "Silver Cog",
    "Brown Engine",
)


@pytest.fixture(scope="module")
def dialogues():
    return json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("company", COMPANIES)
def test_where_am_i_is_one_random_answer(dialogues, company):
    menu = next(
        step
        for step in dialogues[f"{company} Secretary"]["steps"]
        if step.get("type") == "choice"
    )
    steps = next(o["steps"] for o in menu["options"] if o["text"] == "Where am I?")
    assert steps[0] == {"player": "Where am I?"}
    assert steps[1]["type"] == "random"
    assert [option["steps"][0]["npc"] for option in steps[1]["options"]] == [
        f"These are the offices of the {company}.",
        f"This is the official residence of the {company}.",
        f"Why, you are in the headquarters of the {company}.",
    ]
    # The talk goes on after any of the three.
    assert steps[2]["npc"].startswith("We share this floor of the palace")


@pytest.mark.parametrize("company", COMPANIES)
def test_a_secretary_names_only_their_own_company(dialogues, company):
    text = json.dumps(dialogues[f"{company} Secretary"])
    assert f"What did you need of the {company}?" in text
    assert f"I am the head secretary of the {company}." in text
    assert [name for name in COMPANIES if name != company and name in text] == []


def test_the_garden_of_death_notes_are_found_where_live_says(dialogues):
    """Seven recordings of the whole quest agree (242/911948, ticks 1630 and 2482)."""
    variants = dialogues["The Garden of Death"]["variants"]
    first = variants["the-first-dungeon-reading-the-stone-tablet"][0]
    last = variants["the-fourth-dungeon-reading-the-stone-tablet-after-translating-it"]
    assert first["text"] == (
        "As you finish reading, you spot a note stuck to the back of the tablet."
    )
    assert last[1]["steps"][0]["text"] == (
        "As you finish reading, you spot a note on the floor."
    )
    # TSPS keys the note's item box to these two.
    assert (first["id"], last[1]["steps"][0]["id"]) == ("fhVAxZ", "9BxwoT")
