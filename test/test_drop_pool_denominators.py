"""Every main-table row, shared tables included, is stated over the pool it is rolled on."""

import json
from fractions import Fraction
from pathlib import Path

import pytest

from osrsreboxed import items_api
from scripts.drops import drops_tables, drops_wikitext, update

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def exported():
    pages = update.load_monster_wikitext()
    items = drops_tables.ItemIdLookup(items_api.load())

    def build(title, wikitext=None):
        return [
            drops_tables.build_table_json(
                drops_tables.build_table_spec(title.replace(" ", "_"), table, items)
            )
            for table in drops_wikitext.parse_all_drop_tables(wikitext or pages[title])
        ]

    return build


def in_pool(row):
    return not any(row.get(flag) for flag in ("always", "separate_roll", "pre_roll"))


def pool(table):
    return [row for row in table["entries"] if in_pool(row)]


def rates(table, name):
    return [
        Fraction(row["weight"], row["out_of"])
        for row in table["entries"]
        if name in (row.get("name"), row.get("shared_table"))
    ]


def slots(table):
    return sum(row["weight"] for row in pool(table))


def test_no_exported_row_is_over_another_number_than_its_pool():
    tables = json.loads(
        (ROOT / "docs/drops-json/npc-drops.json").read_text(encoding="utf8")
    )["tables"]
    assert [
        table_id
        for table_id, table in tables.items()
        if any(row.get("out_of") != table["main_max_roll"] for row in pool(table))
    ] == []


@pytest.mark.parametrize(
    "title, key, rate, size, used",
    [
        ("Bloodveld", "gem", "1/32", 128, 128),
        ("Chilled jelly", "gem", "1/32", 128, 128),
        ("Werewolf", "gem", "1/256", 512, 512),
        ("Ancient Wyvern", "combatHerb", "2/33", 132, 128),
        # Every published rate of these pages together is exactly one roll.
        ("Butterfly ray", "uncommonSeed", "80/149", 2980, 2980),
        ("Eagle ray", "herb", "35/150", 750, 750),
        ("Mammoth", "herb", "8/128", 640, 640),
    ],
)
def test_an_access_over_another_number_joins_the_pool(
    exported, title, key, rate, size, used
):
    (table,) = exported(title)
    assert rates(table, key) == [Fraction(rate)]
    assert (table["main_max_roll"], slots(table)) == (size, used)


@pytest.mark.parametrize(
    "title, key, rate",
    [
        ("Brutal blue dragon", "rareDrop", "1.5/128"),
        ("H.A.M. Guard", "seed", "9.5/110"),
    ],
)
def test_a_decimal_access_keeps_its_value(exported, title, key, rate):
    numerator, denominator = rate.split("/")
    expected = Fraction(numerator) / int(denominator)
    assert all(rates(table, key) == [expected] for table in exported(title))


def test_an_access_that_is_no_whole_slot_grows_the_pool(exported):
    (table,) = exported(
        "Test monster",
        "{{Infobox Monster|id1 = 1}}\n==Drops==\n===Other===\n"
        "{{DropsLine|name=Coins|quantity=1|rarity=60/90}}\n"
        "{{DropsLine|name=Bones|quantity=1|rarity=20/90}}\n"
        "{{GemDropTable|1/100}}\n",
    )
    assert rates(table, "gem") == [Fraction(1, 100)]
    assert rates(table, "Coins") == [Fraction(60, 90)]
    assert table["main_max_roll"] == 900


def test_a_bloodthirsty_page_rolls_its_own_table_once_and_the_counterparts_nine_times(
    exported,
):
    (table,) = exported("Bloodthirsty Drake")
    assert (table["rolls"], table["main_max_roll"]) == (9, 85)
    assert rates(table, "herb") == [Fraction(5, 85)]
    unique = [row for row in table["entries"] if row.get("section") == "Bloodthirsty"]
    assert all(
        row["separate_roll"] and row["once_per_kill"] and row["roll_group"]
        for row in unique
    )
    # One weighted choice of the group: the page's rates add up to the whole roll.
    assert sum(Fraction(row["weight"], row["out_of"]) for row in unique) == 1
    assert rates(table, "Raw lobster") == [Fraction(5, 435)]


def test_each_location_of_the_bloodthirsty_nechryarch_is_a_table_of_its_own(exported):
    tables = exported("Bloodthirsty Nechryarch")
    assert [(table["rolls"], table["main_max_roll"]) for table in tables] == [
        (9, 232),
        (9, 128),
    ]
    assert all(rates(table, "Raw lobster") == [Fraction(5, 315)] for table in tables)


@pytest.mark.parametrize(
    "title, size, name, rate",
    [
        # Coins before Monkey Madness II, dragon javelin tips after it.
        ("Red dragon", 128, "Mithril 2h sword", "4/128"),
        # Also a spear before Barbarian Training and a hasta after it.
        ("Brutal black dragon", 128, "Rune platelegs", "7/128"),
        # Each place's own rows fill 100.
        ("Ankou", 100, "Death rune", "10/100"),
        # Fishing bait on free worlds, dark fishing bait on members' worlds.
        ("Zombie (Wilderness)", 128, "Cosmic rune", "6/128"),
        # Half slots that would round up to one slot too many.
        ("Nechryael", 232, "gem", "5/116"),
        ("Zulrah", 498, "Flax", "10/249"),
    ],
)
def test_rows_that_exclude_each_other_share_their_slots(
    exported, title, size, name, rate
):
    table = exported(title)[0]
    assert table["main_max_roll"] == size
    assert Fraction(rate) in rates(table, name)


@pytest.mark.parametrize(
    "title, name, lasting, before_the_quest",
    [
        ("Adamant dragon", "Adamant javelin tips", "8/110", "15/110"),
        ("King Black Dragon", "Fire rune", "5/128", "10/128"),
        ("Rune dragon", "Rune javelin tips", "10/127", "15/127"),
    ],
)
def test_a_rate_that_a_quest_lowers_is_split(
    exported, title, name, lasting, before_the_quest
):
    (table,) = exported(title)
    rows = [row for row in table["entries"] if row.get("name") == name]
    gated = [
        any("mode=RequiresNotCompleted" in note for note in row["notes"])
        for row in rows
    ]
    assert gated == [False, True]
    assert not any("mode=RequiresCompleted" in n for row in rows for n in row["notes"])
    assert rates(table, name)[0] == Fraction(lasting)
    assert sum(rates(table, name)) == Fraction(before_the_quest)


@pytest.mark.parametrize(
    "title, name, alone, shared_table",
    [
        ("Lizard", "Fire rune", "4/128", "herb"),
        ("Tortoise", "Steel arrow", "10/128", "seed"),
        ("Tortoise", "Cabbage", "10/128", "herb"),
    ],
)
def test_a_row_that_comes_with_a_shared_table_is_that_rolls_bonus(
    exported, title, name, alone, shared_table
):
    table = next(t for t in exported(title) if rates(t, name))
    assert (table["main_max_roll"], slots(table)) == (128, 128)
    assert Fraction(alone) in rates(table, name)
    (access,) = [r for r in table["entries"] if r.get("shared_table") == shared_table]
    assert name in [bonus["name"] for bonus in access["bonus_drops"]]


@pytest.mark.parametrize(
    "title, seed, rate",
    [
        ("Kurask", "Limpwurt seed", "6/124"),
        ("Deviant spectre", "Limpwurt seed", "10/128"),
        ("Lobstrosity", "Seaweed spore", "6/118"),
        ("Sarachnis", "Yew seed", "1/100"),
        ("Tortoise", "Cabbage seed", "10/128"),
        ("Vampyre kraken", "Rosewood seed", "1/2400"),
    ],
)
def test_a_seed_listed_beside_a_seed_table_is_its_own_drop(exported, title, seed, rate):
    assert all(rates(table, seed) == [Fraction(rate)] for table in exported(title))


def test_only_a_pages_own_surplus_makes_a_pool_larger(exported):
    """A page whose rows cannot be told apart keeps them all; none is cut off."""
    (table,) = exported("Chaos dwarf")
    assert table["main_max_roll"] == slots(table) == 133
