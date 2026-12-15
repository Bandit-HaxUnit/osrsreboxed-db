"""The Birds and the Wasps and Farmer Bea as live sends them (RSProx revision 243, local 1002658)."""

import json
from pathlib import Path

import config
from scripts.dialogues.update import apply_capture_lines

ROOT = Path(__file__).resolve().parents[1]
CIDER_AGAIN = (
    "Alright, me luvver! Want a glass o' cider before headin' off? "
    "Just the thing to give ya a bit o' energy before yer go."
)
REPLAY = "You wanna watch me rehome these bees?"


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


def words(step):
    return step.get("player") or step.get("npc") or step.get("text")


def test_bea_offers_the_cider_again_and_asks_again_after_a_left_cutscene():
    variants = record("The Birds and the Wasps")["variants"]
    again = variants["starting-off-talking-to-bea-again-without-having-had-the-cider"]
    assert again[0]["text"] == CIDER_AGAIN
    assert [option["text"] for option in again[1]["options"]] == [
        "I'd love one.",
        "No thank you.",
    ]
    # The Wiki's own "again" section stays for a player who had the cider.
    assert variants["starting-off-talking-to-bea-again"][0]["text"].startswith(
        "Alright, me luvver! When yer've got me bees"
    )
    replay = variants["getting-the-bees-talking-to-farmer-bea-before-watching-the-bees-move-in"]
    assert [words(step) for step in replay] == [REPLAY, "I'd be delighted!"]


def test_bea_trades_darts_for_a_supply_bag():
    darts = next(
        option
        for node in nodes(record("Farmer Bea"))
        for option in node.get("options", [])
        if option["text"] == "Can I trade in some darts?"
    )
    conditions = {step["text"]: step["steps"] for step in darts["steps"] if step.get("type") == "condition"}
    assert set(conditions) == {
        "If the player has fewer than 35 wasp darts and fewer than 20 killer wasp darts:",
        "If the player has at least 35 wasp darts:",
        "If the player has at least 20 killer wasp darts:",
    }
    for condition, count, kind in (
        ("If the player has at least 35 wasp darts:", 35, "wasp darts"),
        ("If the player has at least 20 killer wasp darts:", 20, "killer wasp darts"),
    ):
        offer, menu = conditions[condition]
        assert words(offer) == f"Yeah I can give yer 1 supply bag. It'll cost yer {count} {kind}. Is tha' okay?"
        assert menu["prompt"] == f"Trade in {count} {kind} for 1 supply bag?"
        yes, no = menu["options"]
        assert [words(step) for step in yes["steps"][:2]] == [
            "Sounds good to me.",
            "Bea gives you 1 supply bag in return for your darts.",
        ]
        assert words(no["steps"][0]) == "Actually, I'll keep them."
        assert all(option["steps"][-1].get("reference") == "other" for option in (yes, no))


def test_the_capture_sources_still_apply_to_the_cached_revisions():
    sources = load(config.DATA_PATH / "dialogues" / "capture-sources.json")
    for name, pages, line in (
        ("The Birds and the Wasps", "quest-pages.json", REPLAY),
        ("Farmer Bea", "wiki-pages.json", "Trade in 35 wasp darts for 1 supply bag?"),
    ):
        page = load(config.DATA_PATH / "dialogues" / pages)[f"Transcript:{name}"]
        raw = apply_capture_lines(name, page["wikitext"], sources[name], page["revision"])
        assert line in raw


def test_bea_opens_her_hunting_gear_shop():
    opens = [
        node for node in nodes(record("Farmer Bea"))
        if node.get("type") == "action" and node.get("target") == "Bea's Hunting Gear"
    ]
    assert opens and all(node["action"] == "open_shop" for node in opens)
    shops = load(ROOT / "docs/shops-items-by-shop.json")
    assert [owner["npc_ids"] for owner in shops["Bea's Hunting Gear"]["owners"]] == [[3218]]


def test_ids_rev_243_gave_to_the_quest_no_longer_index_the_retired_tutors():
    """Rev 243 reuses the Lumbridge tutors' ids for Farmer Bea (3216-3218), the bee dealer (3219-3220) and the
    quest's swarms (5523, 8665); the Wiki marks the tutors' ids hist<id>. A refreshed NPC page must not keep them.
    """
    from scripts.shops.shop_owners import npc_ids_from_wikitext

    pages = load(ROOT / "data/dialogues/npc-pages.json")
    for name, old in (
        ("Melee combat tutor", 3216), ("Ranged combat tutor", 3217), ("Magic combat tutor", 3218),
        ("Crafting tutor", 3220), ("Hatius Cosaintus", 5523), ("Arthur the Clue Hunter", 8665),
    ):
        assert old not in npc_ids_from_wikitext(pages[name]["wikitext"]), name
    assert npc_ids_from_wikitext("{{Infobox NPC\n|name = Crafting tutor\n|id = hist3220,16807\n}}") == [16807]
    index = load(ROOT / "docs/npc-dialogue-index.json")
    for npc_id in ("3216", "3217", "3218", "3220"):
        pages_at = {entry["page"] for entry in index.get(npc_id, [])}
        assert not pages_at & {
            "Transcript:Melee combat tutor", "Transcript:Ranged combat tutor",
            "Transcript:Magic combat tutor", "Transcript:Crafting tutor",
        }, npc_id
    assert {entry["page"] for entry in index["3218"]} == {"Transcript:Farmer Bea", "Transcript:The Birds and the Wasps"}


def test_bea_s_quest_form_3217_indexes_her_quest_talks():
    """Bea is baw_bea (3217) in every quest Talk-to of the capture (local 1002658, ticks 98-1651) and
    baw_bea_3ops (3218) only after completion (1691); the Wiki's infobox lists 3218 alone."""
    index = load(ROOT / "docs/npc-dialogue-index.json")
    assert [entry["page"] for entry in index["3217"]] == ["Transcript:The Birds and the Wasps"]
    variants = index["3217"][0]["variants"]
    assert variants[0] == "starting-off" and len(variants) == 12
    assert "post-quest-talking-to-bea" not in variants


def test_the_honey_buzzard_catch_message_ends_in_a_full_stop():
    """Live sends "You've caught a honey buzzard." at every catch (local 1002658, ticks 1281-1463)."""
    steps = record("The Birds and the Wasps")["variants"]["hunting-the-birds-catching-a-honey-buzzard"]
    assert [step["text"] for step in steps] == ["You've caught a honey buzzard."]
