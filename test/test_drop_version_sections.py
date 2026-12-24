"""A drop version with its own section keeps its own table, and the Wilderness Slayer Cave's pool.

The black dragon's cave table sat under ``==Wilderness Slayer Cave drops==`` beside ``==Drops==``,
so the cave dragons rolled the ordinary table (tsps issue 6216).
"""

import json
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

from scripts.drops import drops_tables, drops_wikitext, included_tables

DATA = Path(__file__).parents[1] / "data"


def item(item_id, name):
    return SimpleNamespace(
        id=item_id,
        name=name,
        wiki_name=name,
        tradeable_on_ge=True,
        duplicate=False,
        noted=False,
        placeholder=False,
        stacked=None,
    )


ITEMS = drops_tables.ItemIdLookup(
    [item(1, "Bones"), item(2, "Coins"), item(3, "Rune axe"), item(4, "Visage")]
)

PAGE = """{{Infobox Monster
|version1 = Regular
|version2 = Cave
|dropversion1 = Regular
|dropversion2 = Wilderness Slayer Cave
|id1 = 10,11
|id2 = 20
}}
==Drops==
===Other===
{{DropsTableHead|dropversion=Regular}}
{{DropsLine|name=Coins|quantity=5|rarity=1/4}}
{{DropsTableBottom}}

==Wilderness Slayer Cave drops==
===Other===
{{DropsTableHead|dropversion=Wilderness Slayer Cave}}
{{DropsLine|name=Rune axe|quantity=1|rarity=1/8}}
{{DropsTableBottom}}

===Deadman mode===
{{DropsTableHead}}
{{DropsLine|name=Visage|quantity=1|rarity=1/1250}}
{{DropsTableBottom}}

==Drops (quest-only)==
{{DropsTableHead}}
{{DropsLine|name=Bones|quantity=1|rarity=Always}}
{{DropsTableBottom}}
"""


def test_a_section_naming_its_own_drop_version_is_that_versions_table():
    tables = drops_wikitext.parse_all_drop_tables(PAGE)

    assert [(t.drop_variant, t.npc_ids, [d.name for d in t.drops]) for t in tables] == [
        ("", [10, 11], ["Coins"]),
        ("Wilderness Slayer Cave", [20], ["Rune axe"]),
    ]


def test_a_version_that_drops_already_names_gets_no_second_table():
    page = PAGE.replace(
        "{{DropsTableHead|dropversion=Regular}}",
        "{{DropsTableHead|dropversion=Wilderness Slayer Cave}}",
    )

    (table,) = drops_wikitext.parse_all_drop_tables(page)
    assert table.npc_ids == [10, 11, 20]


def test_a_page_without_drop_versions_is_read_by_its_infobox_versions():
    # Magic axe: "Normal" keeps ==Drops==, "Catacombs of Kourend" has ==Catacombs drops==.
    page = """{{Infobox Monster
|version1 = Normal
|version2 = Catacombs of Kourend
|combat = 42
|id1 = 2844
|id2 = 7269
}}
==Drops==
===100%===
{{DropsTableHead}}
{{DropsLine|name=Bones|quantity=1|rarity=Always}}
{{DropsTableBottom}}
==HEADING==
===Battleaxes===
{{DropsTableHead}}
{{DropsLine|name=Rune axe|quantity=1|rarity=1/500}}
{{DropsTableBottom}}
==Changes==
"""

    def tables(heading):
        return [
            (t.drop_variant, t.npc_ids, [d.name for d in t.drops])
            for t in drops_wikitext.parse_all_drop_tables(
                page.replace("HEADING", heading)
            )
        ]

    assert tables("Catacombs drops") == [
        ("", [2844], ["Bones"]),
        ("Catacombs of Kourend", [7269], ["Rune axe"]),
    ]
    # A heading that names no infobox version, or both, says nothing about who drops it.
    for heading in ("Quest drops", "Level 42 drops"):
        assert tables(heading) == [("", [2844, 7269], ["Bones"])], heading


def corpus():
    monsters = DATA / "monsters/monsters-wiki-page-text.json"
    includes = DATA / "drops/included-templates-wiki-page-text.json"
    pages = json.loads(monsters.read_text(encoding="utf-8"))
    templates = {
        title.split(":", 1)[1]: text
        for title, text in json.loads(includes.read_text(encoding="utf-8")).items()
    }
    return pages, templates


def test_every_cave_supply_pool_drops_one_row_at_the_pages_access_chance():
    pages, templates = corpus()
    chances = {}
    for title, page in pages.items():
        if not included_tables.exclusive_tertiary_titles(page):
            continue
        for table in drops_wikitext.parse_all_drop_tables(
            page, included_templates=templates, page_title=title
        ):
            rows = [d for d in table.drops if d.roll_group]
            if rows:
                assert title not in chances, title
                assert len(rows) == 23, title
                chances[title] = (
                    sum(Fraction(d.rarity) for d in rows),
                    table.npc_ids,
                )

    assert {title: chance for title, (chance, _) in chances.items()} == {
        "Abyssal demon": Fraction(80, 100),
        "Ankou": Fraction(66, 100),
        "Black demon": Fraction(91, 100),
        "Black dragon": Fraction(91, 100),
        "Dust devil": Fraction(64, 100),
        "Greater Nechryael": Fraction(92, 100),
        "Greater demon": Fraction(68, 100),
        "Green dragon": Fraction(62, 100),
        "Hellhound": Fraction(85, 100),
        "Ice giant": Fraction(73, 100),
        "Jelly": Fraction(76, 100),
        "Lesser demon": Fraction(64, 100),
    }
    assert chances["Black dragon"][1] == [7861, 7862, 7863]
    assert chances["Ice giant"][1] == [7878, 7879, 7880]


def test_the_pool_is_exported_as_one_exclusive_tertiary_group():
    pages, templates = corpus()
    (table,) = [
        t
        for t in drops_wikitext.parse_all_drop_tables(
            pages["Black dragon"],
            included_templates=templates,
            page_title="Black dragon",
        )
        if 7861 in t.npc_ids
    ]
    pool = [d for d in table.drops if d.roll_group]
    lookup = drops_tables.ItemIdLookup(
        [item(i, name) for i, name in enumerate({d.name for d in pool}, start=100)]
    )

    spec = drops_tables.build_table_spec("Black_dragon", table, lookup)

    (group,) = spec.tertiary_groups
    assert group["type"] == "exclusive"
    assert group["source_access"] == {"weight": 91, "out_of": 100}
    assert not any(entry.roll_group for entry in spec.tertiary)
    rates = {
        row["name"]: Fraction(row["weight"], row["out_of"]) for row in group["entries"]
    }
    assert sum(rates.values()) == Fraction(91, 100)
    # Template weights out of 1110: anglerfish 150, trouver parchment 1.
    assert rates["Blighted anglerfish"] == Fraction(91, 100) * Fraction(150, 1110)
    assert rates["Trouver parchment"] == Fraction(91, 100) * Fraction(1, 1110)


def test_the_catacombs_magic_axe_rolls_its_own_battleaxes():
    pages, templates = corpus()
    normal, catacombs = drops_wikitext.parse_all_drop_tables(
        pages["Magic axe"], included_templates=templates, page_title="Magic axe"
    )

    assert (normal.npc_ids, catacombs.npc_ids) == ([2844], [7269])
    assert [(d.name, d.rarity) for d in normal.drops][0] == ("Iron battleaxe", "Always")
    axes = [(d.name, Fraction(d.rarity)) for d in catacombs.drops if "battleaxe" in d.name]
    assert axes == [
        ("Iron battleaxe", Fraction(475, 500)),
        ("Steel battleaxe", Fraction(10, 500)),
        ("Mithril battleaxe", Fraction(10, 500)),
        ("Adamant battleaxe", Fraction(4, 500)),
        ("Rune battleaxe", Fraction(1, 500)),
    ]
