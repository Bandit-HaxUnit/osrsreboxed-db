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
            for table in drops_wikitext.parse_all_drop_tables(
                wikitext or pages[title], page_title=title
            )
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


@pytest.mark.parametrize(
    "title, name, rate, size",
    [
        ("H.A.M. Guard", "Ham shirt", "1.33/110", 11000),
        ("Cave kraken", "Rune med helm", "6.5/200", 400),
        ("Kraken", "Rusty sword", "1.75/128", 512),
        ("Drake", "Raw shark", "1.5/93", 186),
        ("Guardian Drake", "Shark lure", "1.5/93", 186),
        ("Sulphur Lizard", "Iron ore", "21.5/128", 256),
        ("Phantom Muspah", "Manta ray", "2.5/235", 940),
    ],
)
def test_a_decimal_rate_keeps_its_value_in_a_pool_with_room(
    exported, title, name, rate, size
):
    numerator, denominator = rate.split("/")
    (table,) = exported(title)
    assert rates(table, name) == [Fraction(numerator) / int(denominator)]
    assert table["main_max_roll"] == size


@pytest.mark.parametrize(
    "title, size, used, first, partners",
    [
        ("Chaos Fanatic", 128, 128, "Uncut emerald", ["Uncut sapphire"]),
        ("Crazy archaeologist", 128, 127, "Uncut emerald", ["Uncut sapphire"]),
        # "There is a chance": only the page's total says that it is always.
        ("Mithril dragon", 128, 128, "Rune battleaxe", ["Shark"]),
    ],
)
def test_rows_that_come_together_are_one_slot(
    exported, title, size, used, first, partners
):
    (table,) = exported(title)
    assert (table["main_max_roll"], most_slots(table)) == (size, used)
    # The mithril dragon has a second rune battleaxe row, at 8/128, that comes alone.
    joined = [
        [bonus["name"] for bonus in row["bonus_drops"]]
        for row in pool(table)
        if row.get("name") == first and row.get("bonus_drops")
    ]
    assert joined == [partners]


def most_slots(table):
    """The slots in use for the player who has more of them, by Monkey Madness II."""
    gated = {"RequiresCompleted": 0, "RequiresNotCompleted": 0}
    for row in pool(table):
        for mode in gated:
            if any(f"mode={mode})" in note for note in row.get("notes") or []):
                gated[mode] += row["weight"]
    return slots(table) - min(gated.values())


def test_a_chance_of_a_pair_joins_nothing_while_the_page_has_room(exported):
    note = "There is a chance players will receive a shark together with a rune mace"
    page = (
        "{{{{Infobox Monster|id1 = 1}}}}\n==Drops==\n===Other===\n"
        "{{{{DropsLine|name=Shark|quantity=1|rarity=4/128|raritynotes=<ref group=d>{0}</ref>}}}}\n"
        "{{{{DropsLine|name=Rune mace|quantity=1|rarity=4/128|raritynotes=<ref group=d>{0}</ref>}}}}\n"
        "{{{{DropsLine|name=Bones|quantity=1|rarity={1}/128}}}}\n"
    )
    (roomy,) = exported("Test monster", page.format(note, 120))
    (full,) = exported("Test monster", page.format(note, 124))
    assert [row["name"] for row in pool(roomy)] == ["Shark", "Rune mace", "Bones"]
    assert [row["name"] for row in pool(full)] == ["Shark", "Bones"]
    assert roomy["main_max_roll"] == full["main_max_roll"] == 128


def test_a_rate_over_thousands_is_read_past_its_comma(exported):
    """The curved bone is 1/5,012.5, not 1/5."""
    (table,) = exported("Zombie (Sepulchre of Death)")
    (bone,) = [r for r in table["tertiary"] if r["name"] == "Curved bone"]
    assert (bone["weight"], bone["out_of"]) == (1, 5013)


def test_the_sepulchres_bones_come_as_the_page_groups_them(exported):
    (table,) = exported("Zombie (Sepulchre of Death)")
    assert table["main_max_roll"] == 256
    got = {
        tuple(
            (item["name"], item["quantity"][0])
            for item in (row, *row.get("bonus_drops", []))
        ): row["weight"]
        for row in pool(table)
        if (row.get("name") or "").lower().endswith("bones")
    }
    # 7/256 for the members' drops, and "a 5/256 chance to receive 3x bones together with
    # 6x big bones, and a separate 10/256 chance to receive 6x big bones by themselves".
    assert got[(("Bones", 10), ("Big bones", 10), ("Dragon bones", 2))] == 1
    assert got[(("Big bones", 1), ("Dragon bones", 1))] == 5
    assert got[(("Dragon bones", 3),)] == 1
    assert got[(("Bones", 3), ("Big bones", 6))] == 5
    assert got[(("Big bones", 6),)] == 10


@pytest.mark.parametrize(
    "title, coins",
    [
        ("Sea Snake Hatchling", 60),
        ("Sea Snake Young", 60),
        # Its page has 41/128 and leaves 18 slots empty (its casket is one slot more).
        ("Giant Sea Snake", 59),
    ],
)
def test_a_sea_snake_gives_herbs_and_seeds_only_on_its_south_west_tile(
    exported, title, coins
):
    (table,) = exported(title)
    assert not rates(table, "herb") and not rates(table, "uncommonSeed")
    (row,) = [
        r for r in pool(table) if r.get("name") == "Coins" and r["quantity"] == [44, 44]
    ]
    assert row["weight"] == coins
    assert table["main_max_roll"] == slots(table) == 128
    tile = table["south_west_tile"]
    assert tile["in_place_of"] == {
        "item_id": 995,
        "name": "Coins",
        "quantity": [44, 44],
    }
    assert [(r["shared_table"], r["weight"], r["out_of"]) for r in tile["entries"]] == [
        ("herb", 5, 128),
        ("uncommonSeed", 14, 128),
    ]


def test_only_the_sea_snakes_have_rows_for_their_south_west_tile():
    tables = json.loads(
        (ROOT / "docs/drops-json/npc-drops.json").read_text(encoding="utf8")
    )["tables"]
    assert {key for key, table in tables.items() if table.get("south_west_tile")} == {
        "giant_sea_snake",
        "sea_snake_hatchling",
        "sea_snake_young",
    }


SOUTH_WEST_TILE = "when the player stands on the south-west tile of the monster"


def south_west_page(rows, circumstances=SOUTH_WEST_TILE):
    return (
        "{{Infobox Monster|id1 = 1}}\n==Drops==\n===Other===\n"
        + "\n".join(
            "{{DropsLine|name=%s|quantity=%s|rarity=%s}}" % row for row in rows
        )
        + "\n===Herbs===\nThe herb drop table is only rolled in rare circumstances "
        + circumstances
        + " at the moment the drop is rolled.\n\n{{HerbDropTableInfo|5/128}}\n"
    )


@pytest.mark.parametrize(
    "rows, reason",
    [
        ([("Coins", "43", "60/128")], "nothing stands in"),
        ([("Coins", "44", "60/100")], "nothing stands in"),
        ([("Coins", "44", "4/128"), ("Seaweed", "1", "124/128")], "do not fit"),
    ],
)
def test_a_south_west_tile_table_without_a_row_to_replace_is_refused(
    exported, rows, reason
):
    with pytest.raises(ValueError, match="Test_monster: .*" + reason):
        exported("Test monster", south_west_page(rows))


@pytest.mark.parametrize(
    "circumstances",
    ["when the player stands on the southwest tile", "when the player has a shield"],
)
def test_other_rare_circumstances_stop_the_dump(exported, circumstances):
    """Unread, they would put the table on every kill's roll."""
    page = south_west_page([("Coins", "44", "60/128")], circumstances)
    with pytest.raises(ValueError, match="Test monster: unknown circumstances"):
        exported("Test monster", page)


def test_a_comma_in_the_south_west_tile_sentence_changes_nothing(exported):
    rows = [("Coins", "44", "60/128")]
    (table,) = exported("Test monster", south_west_page(rows, ", " + SOUTH_WEST_TILE))
    assert not rates(table, "herb")
    assert [r["shared_table"] for r in table["south_west_tile"]["entries"]] == ["herb"]


@pytest.mark.parametrize(
    "title, club, spear",
    [
        ("Cave goblin guard", 5335, 5334),
        ("Guard (Cave goblin)", 2316, 2317),
    ],
)
def test_each_cave_goblin_guard_drops_its_own_weapon(title, club, spear):
    parsed = drops_wikitext.parse_all_drop_tables(update.load_monster_wikitext()[title])
    weapons = {
        npc_id: {drop.name for drop in table.drops} & {"Bone club", "Bone spear"}
        for table in parsed
        for npc_id in table.npc_ids
    }
    assert weapons == {club: {"Bone club"}, spear: {"Bone spear"}}


def test_the_defenders_take_no_slots_of_the_other_drops(exported):
    top = next(t for t in exported("Cyclops") if rates(t, "Rune defender"))
    assert top["main_max_roll"] == 100
    defenders = [row for row in top["entries"] if row.get("section") == "Defenders"]
    assert len(defenders) == 7
    assert {row["roll_group"] for row in defenders} == {"defenders"}
    assert all(row["separate_roll"] for row in defenders)
    assert {Fraction(row["weight"], row["out_of"]) for row in defenders} == {
        Fraction(2, 100)
    }
