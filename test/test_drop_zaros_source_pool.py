"""Zarosian spiritual creatures: the Ancient ceremonial unique shares the main roll at the
Wiki's exact rates.

Spiritual mage (Zaros): "There is a 1 in 128 chance of hitting the unique drop table.",
five pieces at 1/640, herbs 3.125/2.5/2.5/8.875 over 128. Rounding the herbs to 3/3/3/9
filled the 128 slots and pushed the robes to an independent 1/640 roll each.
"""

import json
from fractions import Fraction
from pathlib import Path

import pytest

from osrsreboxed import items_api
from scripts.drops import drops_tables, drops_wikitext

ROOT = Path(__file__).parents[1]
ROBES = {
    "Ancient ceremonial mask",
    "Ancient ceremonial top",
    "Ancient ceremonial legs",
    "Ancient ceremonial gloves",
    "Ancient ceremonial boots",
}


@pytest.fixture(scope="module")
def corpus():
    pages = json.loads(
        (ROOT / "data/monsters/monsters-wiki-page-text.json").read_text(encoding="utf8")
    )
    return pages, drops_tables.ItemIdLookup(items_api.load())


def zaros_table(corpus, page, text=None):
    pages, items = corpus
    for table in drops_wikitext.parse_all_drop_tables(text or pages[page]):
        if table.drop_variant == "Zaros":
            return drops_tables.build_table_json(
                drops_tables.build_table_spec(page.replace(" ", "_"), table, items)
            )
    raise AssertionError(f"no Zaros table on {page}")


def rate(row):
    return Fraction(row["weight"], row["out_of"])


def test_mage_herbs_keep_the_wiki_rates_and_the_robes_share_the_main_roll(corpus):
    table = zaros_table(corpus, "Spiritual mage")
    rows = table["entries"]
    assert table["main_max_roll"] == 5120
    assert not any(row.get("separate_roll") for row in rows)
    herbs = {row["name"]: rate(row) for row in rows if row.get("section") == "Herbs"}
    assert herbs == {
        "Grimy avantoe": Fraction(3125, 128000),
        "Grimy ranarr weed": Fraction(25, 1280),
        "Grimy snapdragon": Fraction(25, 1280),
        "Grimy torstol": Fraction(8875, 128000),
    }
    robes = [row for row in rows if row.get("name") in ROBES]
    assert len(robes) == 5
    assert all(rate(row) == Fraction(1, 640) for row in robes)
    assert sum(rate(row) for row in robes) == Fraction(1, 128)
    # One roll: every row, the gem table access included, fills the pool exactly once.
    assert sum(row["weight"] for row in rows) == table["main_max_roll"]
    assert all(row["out_of"] == table["main_max_roll"] for row in rows)


def test_ranger_robes_take_the_one_slot_its_rows_leave(corpus):
    table = zaros_table(corpus, "Spiritual ranger")
    rows = table["entries"]
    assert table["main_max_roll"] == 640
    assert not any(row.get("separate_roll") for row in rows)
    assert sum(row["weight"] for row in rows) == 640
    robes = [row for row in rows if row.get("name") in ROBES]
    assert [rate(row) for row in robes] == [Fraction(1, 640)] * 5
    assert {row.get("shared_table"): rate(row) for row in rows if "shared_table" in row} == {
        "gem": Fraction(1, 128),
        "usefulHerb": Fraction(10, 128),
    }


def test_warrior_is_not_reviewed_because_its_rows_already_overfill_128(corpus):
    table = zaros_table(corpus, "Spiritual warrior")
    robes = [row for row in table["entries"] if row.get("name") in ROBES]
    assert all(row.get("separate_roll") for row in robes)


def test_a_reviewed_source_that_stops_fitting_raises(corpus):
    pages, _ = corpus
    changed = pages["Spiritual mage"].replace(
        "|name=Grimy torstol|quantity=1|rarity=8.875/128}}",
        "|name=Grimy torstol|quantity=1|rarity=9.875/128}}",
    )
    assert changed != pages["Spiritual mage"]
    with pytest.raises(ValueError, match="reviewed source pool no longer fits"):
        zaros_table(corpus, "Spiritual mage", changed)


def test_unreviewed_tables_keep_their_separate_rolls(corpus):
    # Same shape (five 1/640 robes in the one free slot), not reviewed here.
    pages, items = corpus
    table = drops_wikitext.parse_all_drop_tables(pages["Blood Reaver"])[0]
    exported = drops_tables.build_table_json(
        drops_tables.build_table_spec("Blood_Reaver", table, items)
    )
    robes = [row for row in exported["entries"] if row.get("name") in ROBES]
    assert robes and all(row.get("separate_roll") for row in robes)


def test_committed_export_has_the_exact_pools():
    tables = json.loads(
        (ROOT / "docs/drops-json/npc-drops.json").read_text(encoding="utf8")
    )["tables"]
    assert tables["spiritual_mage_drop_table_zaros"]["main_max_roll"] == 5120
    assert tables["spiritual_ranger_drop_table_zaros"]["main_max_roll"] == 640
