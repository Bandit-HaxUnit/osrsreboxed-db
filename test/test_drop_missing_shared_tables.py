"""Shared tables the dumper used to skip without a word: allotment and tree-herb seeds,
talismans, bird nests, and Fossil Island's fossil roll."""

import json
import logging
from fractions import Fraction
from pathlib import Path

import pytest

from osrsreboxed import items_api
from scripts.drops import drops_tables, drops_wikitext, update

FOSSILS = {
    "Numulite": 180,
    "Unidentified small fossil": 10,
    "Unidentified medium fossil": 5,
    "Unidentified large fossil": 4,
    "Unidentified rare fossil": 1,
}


@pytest.fixture(scope="module")
def corpus():
    root = Path(__file__).parents[1]
    pages = json.loads(
        (root / "data/monsters/monsters-wiki-page-text.json").read_text(encoding="utf8")
    )
    return pages, drops_tables.ItemIdLookup(items_api.load())


def exported(corpus, title):
    pages, items = corpus
    return [
        drops_tables.build_table_json(
            drops_tables.build_table_spec(title, table, items)
        )
        for table in drops_wikitext.parse_all_drop_tables(pages[title])
    ]


def accesses(corpus, title, key):
    return [
        row
        for table in exported(corpus, title)
        for row in table["entries"]
        if row.get("shared_table") == key
    ]


@pytest.mark.parametrize(
    "title,key,rates",
    [
        ("Cave crawler", "allotmentSeed", ["26/128"]),
        ("Cave horror", "allotmentSeed", ["15/128"]),
        ("Sourhog", "allotmentSeed", ["15/110"]),
        ("Rock lobster", "allotmentSeed", ["1/128"]),
        ("Rock lobster", "talisman", ["4/128"]),
        ("Dagannoth (Waterbirth Island)", "talisman", ["5/128", "4/128"]),
        ("Dagannoth Rex", "talisman", ["1/128"]),
        ("Wallasalki", "talisman", ["8/128"]),
        ("Abyssal Sire", "talisman", ["3/139"]),
        ("Abyssal Sire", "treeHerbSeed", ["5/139"]),
        ("Lizardman shaman", "treeHerbSeed", ["10/500"]),
        ("Tormented Demon", "treeHerbSeed", ["1/51"]),
        ("Frigatebird", "birdNest", ["4/50"]),
    ],
)
def test_the_page_rolls_the_shared_table_at_its_published_rate(
    corpus, title, key, rates
):
    rows = accesses(corpus, title, key)
    assert [Fraction(row["weight"], row["out_of"]) for row in rows] == [
        Fraction(rate) for rate in rates
    ]


@pytest.mark.parametrize(
    "title,key",
    [
        ("Long-tailed Wyvern", "treeHerbSeed"),
        ("Spitting Wyvern", "treeHerbSeed"),
        ("Taloned Wyvern", "treeHerbSeed"),
        ("Shellbane gryphon", "allotmentSeed"),
    ],
)
def test_a_page_that_writes_the_seeds_out_itself_does_not_roll_them_again(
    corpus, title, key
):
    assert not accesses(corpus, title, key)
    seeds = [
        row
        for table in exported(corpus, title)
        for row in table["entries"]
        if row.get("name") == "Watermelon seed"
    ]
    assert len(seeds) == 1


@pytest.mark.parametrize(
    "title,multiplier,overrides",
    [
        ("Vorkath", None, None),
        ("Abyssal Sire", [2, 2], None),
        ("Demonic gorilla", [2, 2], None),
        ("Alchemical Hydra", [2, 3], {"Watermelon seed": [30, 45]}),
        ("Phantom Muspah", [3, 3], {"Watermelon seed": [49, 49]}),
    ],
)
def test_a_page_keeps_its_own_quantities_for_the_shared_table(
    corpus, title, multiplier, overrides
):
    rows = accesses(corpus, title, "treeHerbSeed")
    assert rows
    for row in rows:
        assert row.get("quantity_multiplier") == multiplier
        assert row.get("quantity_overrides") == overrides


def test_vorkaths_own_seed_drops_are_kept_beside_the_shared_table(corpus):
    # The page folds these 1/150 main-table drops into the shared table's displayed rates.
    seeds = {
        row["name"]: (row["weight"], row["out_of"], row["quantity"])
        for table in exported(corpus, "Vorkath")
        for row in table["entries"]
        if row.get("section") == "Seeds" and "name" in row
    }
    assert seeds == {
        "Snapdragon seed": (1, 150, [1, 1]),
        "Torstol seed": (1, 150, [1, 1]),
    }


def test_a_combined_seed_rate_that_cannot_be_split_stops_the_dump():
    source = """
{{Infobox Monster|id=1}}
==Drops==
===Seeds===
{{TreeHerbSeedDropLines|3/150|TorstolSeedRarity=1/80}}
"""
    with pytest.raises(ValueError, match="combined seed rate"):
        drops_wikitext.parse_all_drop_tables(source)


@pytest.mark.parametrize(
    "title,fossil,numulites",
    [
        ("Ammonite Crab", 3, [5, 14]),
        ("Ancient Wyvern", 12, [5, 24]),
        ("Deranged archaeologist", 12, [5, 32]),
        ("Hoop Snake", 3, [5, 14]),
        ("Lobstrosity", 5, [5, 14]),
        ("Long-tailed Wyvern", 10, [5, 24]),
        ("Spitting Wyvern", 10, [5, 24]),
        ("Taloned Wyvern", 10, [5, 24]),
        ("Tar Monster", 5, [5, 14]),
    ],
)
def test_the_fossil_roll_gives_at_most_one_of_its_five_rows(
    corpus, title, fossil, numulites
):
    groups = [
        group
        for table in exported(corpus, title)
        for group in table.get("tertiary_groups") or []
        if any(row["name"] == "Numulite" for row in group["entries"])
    ]
    assert len(groups) == 1
    (group,) = groups
    assert group["type"] == "exclusive"
    assert {
        row["name"]: Fraction(row["weight"], row["out_of"]) for row in group["entries"]
    } == {name: Fraction(weight * fossil, 3500) for name, weight in FOSSILS.items()}
    assert all(isinstance(row["item_id"], int) for row in group["entries"])
    assert group["entries"][0]["quantity"] == numulites


def test_the_frigatebirds_rows_share_one_roll(corpus):
    (table,) = exported(corpus, "Frigatebird")
    rows = [row for row in table["entries"] if not row.get("always")]
    assert table["main_max_roll"] == 500
    assert not any(row.get("separate_roll") for row in rows)
    assert {row["out_of"] for row in rows} == {500}
    assert sum(row["weight"] for row in rows) == 500
    assert next(r["weight"] for r in rows if r.get("shared_table")) == 40


def test_the_zygomites_fossils_carry_the_places_note(corpus):
    # One NPC id stands on Fossil Island and in Varlamore, so the rows must say where.
    note = "Only dropped by ancient zygomites on Fossil Island."
    (table,) = exported(corpus, "Ancient Zygomite")
    (group,) = table["tertiary_groups"]
    assert [row["name"] for row in group["entries"]] == list(FOSSILS)
    assert all(row["notes"] == [note] for row in group["entries"])
    assert note in next(
        row["notes"] for row in table["entries"] if row.get("name") == "Volcanic ash"
    )


def test_the_shared_tables_themselves_are_exported():
    items = drops_tables.ItemIdLookup(items_api.load())
    tables = drops_tables.export_shared_subtables(
        update.load_shared_table_wikitext(), items
    )
    for key, rows, pool in (
        ("allotmentSeed", 8, 128),
        ("treeHerbSeed", 16, 250),
        ("birdNest", 5, 100),
        ("talisman", 9, 70),
    ):
        entries = tables[key]["entries"]
        assert len(entries) == rows
        assert all(isinstance(row["item_id"], int) for row in entries)
        assert len({row["item_id"] for row in entries}) == rows
        assert sum(int(row["rarity_raw"].split("/")[0]) for row in entries) == pool
        assert {row["rarity_raw"].split("/")[1] for row in entries} == {str(pool)}
    assert {row["name"]: row["item_id"] for row in tables["birdNest"]["entries"]} == {
        "Bird nest (seeds)": 22798,
        "Bird nest (ring)": 5074,
        "Bird nest (red egg)": 5070,
        "Bird nest (blue egg)": 5072,
        "Bird nest (green egg)": 5071,
    }


def test_an_unknown_drop_template_is_reported(caplog):
    source = """
{{Infobox Monster|id=1}}
==Drops==
===Other===
{{DropsTableHead}}
{{DropsLine|name=Coins|quantity=8|rarity=24/128}}
{{PearlDropLines|3/128}}
{{CatacombsDropTable|hitpoints=10}}
{{DropsTableBottom}}
"""
    with caplog.at_level(logging.WARNING):
        drops_wikitext.parse_all_drop_tables(source, page_title="Test monster")
    assert [record.getMessage() for record in caplog.records] == [
        "Test monster: {{PearlDropLines}} is not a drop template this dumper reads; its drops are missing"
    ]
