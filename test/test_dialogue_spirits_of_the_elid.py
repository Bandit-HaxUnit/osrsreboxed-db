"""Spirits of the Elid's lines and menus as live sends them (RSProx revision 243)."""

import json
from pathlib import Path

import config
from scripts.dialogues.update import apply_capture_lines

ROOT = Path(__file__).resolve().parents[1]
AGREE = "Ok I agree to the deal."
DEAL = "Maybe I can make a deal for it?"
PAGES = (
    ("Spirits of the Elid", "quest-pages.json"),
    ("Awusah the Mayor", "wiki-pages.json"),
    ("Ghaslor the Elder", "wiki-pages.json"),
)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def record(name):
    return load(ROOT / "docs/npc-dialogues.json")[name]


def said(value):
    return {
        node.get("text") or node.get("npc")
        for node in nodes(value)
        if node.get("text") or node.get("npc")
    }


def menus(value):
    return [
        [option["text"] for option in node["options"]]
        for node in nodes(value)
        if node.get("type") == "choice"
    ]


def test_neither_townsman_guesses_the_players_gender():
    quest = said(record("Spirits of the Elid"))
    assert (
        "Many salutations to you. Have you made any progress in uncovering "
        "the reasons for our curse yet?"
    ) in quest
    assert "Good day to you." in quest
    assert "Good day to you." in said(record("Ghaslor the Elder"))
    assert (
        "Thank you, friend. The town is saved and the water is flowing freely."
        in said(record("Awusah the Mayor"))
    )
    for name, _ in PAGES:
        for text in said(record(name)):
            assert "young man" not in text
            assert "young lady" not in text
            assert "madam" not in text


def test_the_thieving_line_says_your_once():
    quest = said(record("Spirits of the Elid"))
    assert (
        "You use your Thieving skills to remove the block without "
        "triggering the spikes." in quest
    )
    assert not any("your your" in text for text in quest)


def test_the_genie_offers_the_deal_in_a_menu_of_its_own():
    genie = record("Spirits of the Elid")["variants"][
        "the-crevice-talking-to-the-genie"
    ]
    offered = [menu for menu in menus(genie) if DEAL in menu]
    assert offered
    assert all(
        menu == [DEAL, "I'm not sure they know you're down here."] for menu in offered
    )
    assert any(
        menu
        == [
            "Isn't that a little harsh?",
            "How am I meant to remove someone's soul?",
            AGREE,
            "No way am I agreeing to that.",
        ]
        for menu in menus(genie)
    )


def test_a_repeated_menu_leaves_out_the_option_just_picked():
    quest = record("Spirits of the Elid")
    references = {
        node["reference"]
        for node in nodes(quest)
        if node.get("type") == "jump" and "reference" in node
    }
    assert "without" in references
    assert "previous" not in references


def test_the_capture_sources_still_apply_to_the_cached_revisions():
    sources = load(config.DATA_PATH / "dialogues" / "capture-sources.json")
    for name, pages in PAGES:
        page = load(config.DATA_PATH / "dialogues" / pages)[f"Transcript:{name}"]
        raw = apply_capture_lines(
            name, page["wikitext"], sources[name], page["revision"]
        )
        assert raw != page["wikitext"]
