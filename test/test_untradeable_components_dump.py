"""
Description:
Tests for module: scripts/components

###############################################################################
This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.
This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
You should have received a copy of the GNU General Public License
along with this program.  If not, see <http://www.gnu.org/licenses/>.
###############################################################################
"""

import json

from scripts.components.update import components_dump, write_dump


def item(page, name, *ids, tradeable=False, sub=None):
    row = {"page_name": page, "page_name_sub": sub or page, "item_name": name}
    row["item_id"] = [str(i) for i in ids]
    if tradeable:
        row["tradeable"] = ""
    return row


def recipe(output, *materials):
    production = {
        "materials": [{"name": name, "quantity": str(qty)} for name, qty in materials],
        "output": {"name": output, "quantity": "1"},
    }
    return {
        "page_name": output,
        "page_name_sub": output,
        "production_json": json.dumps(production),
    }


ITEMS = [
    item("Abyssal whip", "Abyssal whip", 4151, tradeable=True),
    item("Kraken tentacle", "Kraken tentacle", 12004, tradeable=True),
    item("Abyssal tentacle", "Abyssal tentacle", 12006),
    item("Crystal armour seed", "Crystal armour seed", 23956, tradeable=True),
    item("Crystal shard", "Crystal shard", 23962),
    item("Crystal of Meilyr", "Crystal of Meilyr", 23833),
    item("Crystal body", "Crystal body", 23975),
    item("Crystal body (Amlodd)", "Crystal body (Amlodd)", 27711),
    item("Blue Moon tassets", "Blue Moon tassets", 29016, tradeable=True, sub="#New"),
    item("Blue Moon tassets", "Blue Moon tassets", 29039, sub="#Used"),
    item("Blue Moon tassets", "Blue Moon tassets (broken)", 29061, sub="#Broken"),
    item("Ring of suffering", "Ring of suffering", 19550, tradeable=True),
    item("Ring of suffering (i)", "Ring of suffering (i)", 19710, sub="#Uncharged"),
    item("Ring of suffering (i)", "Ring of suffering (ri)", 20657, sub="#Recoil"),
    item("Fire cape", "Fire cape", 6570),
]


def test_an_untradeable_takes_its_recipes_materials_by_id():
    dump = components_dump(
        {
            "items": ITEMS,
            "recipes": [
                recipe("Abyssal tentacle", ("Abyssal whip", 1), ("Kraken tentacle", 1))
            ],
        }
    )
    assert dump[12006] == {
        "name": "Abyssal tentacle",
        "source": "recipe",
        "components": [[4151, 1], [12004, 1]],
    }
    assert 6570 not in dump, "nothing it is made of, nothing in the dump"


def test_the_recipe_with_fewest_untradeable_materials_wins():
    dump = components_dump(
        {
            "items": ITEMS,
            "recipes": [
                recipe(
                    "Crystal body",
                    ("Crystal body (Amlodd)", 1),
                    ("Crystal of Meilyr", 1),
                ),
                recipe(
                    "Crystal body", ("Crystal armour seed", 3), ("Crystal shard", 150)
                ),
            ],
        }
    )
    assert dump[23975]["components"] == [[23956, 3], [23962, 150]]


def test_a_recipe_with_an_unknown_material_or_its_own_output_is_left_out():
    dump = components_dump(
        {
            "items": ITEMS,
            "recipes": [
                recipe("Abyssal tentacle", ("Abyssal whip", 1), ("No such item", 1)),
                recipe("Crystal body", ("Crystal body", 1), ("Crystal shard", 100)),
            ],
        }
    )
    assert 12006 not in dump and 23975 not in dump


def test_a_used_version_is_its_tradeable_new_version_and_broken_gets_nothing():
    dump = components_dump({"items": ITEMS, "recipes": []})
    assert dump[29039] == {
        "name": "Blue Moon tassets",
        "source": "base",
        "components": [[29016, 1]],
    }
    assert 29061 not in dump


def test_a_version_without_a_recipe_points_at_the_version_with_one():
    dump = components_dump(
        {
            "items": ITEMS,
            "recipes": [recipe("Ring of suffering (i)", ("Ring of suffering", 1))],
        }
    )
    assert dump[19710]["components"] == [[19550, 1]]
    assert dump[20657] == {
        "name": "Ring of suffering (ri)",
        "source": "version",
        "components": [[19710, 1]],
    }


def test_the_dump_is_one_item_per_line_and_reproducible(tmp_path):
    export = {
        "items": ITEMS,
        "recipes": [
            recipe("Abyssal tentacle", ("Abyssal whip", 1), ("Kraken tentacle", 1))
        ],
    }
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    write_dump(components_dump(export), first)
    write_dump(components_dump(json.loads(json.dumps(export))), second)
    assert first.read_bytes() == second.read_bytes()
    lines = first.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "{" and lines[-1] == "}"
    assert json.loads(first.read_text(encoding="utf-8"))["12006"]["source"] == "recipe"


def test_a_material_name_means_the_item_on_the_page_of_that_name():
    items = ITEMS + [
        # An event copy with the same name on a qualified page, a lower ID and tradeable.
        item("Abyssal whip (Last Man Standing)", "Abyssal whip", 20405, tradeable=True),
        item("Abyssal tentacle (or)", "Abyssal tentacle (or)", 26484),
        item("Abyssal tentacle (Pete)", "Abyssal tentacle", 3461),
        item("Ornament kit", "Ornament kit", 26421, tradeable=True),
    ]
    dump = components_dump(
        {
            "items": items,
            "recipes": [
                recipe("Abyssal tentacle", ("Abyssal whip", 1), ("Kraken tentacle", 1)),
                recipe(
                    "Abyssal tentacle (or)",
                    ("Abyssal tentacle", 1),
                    ("Ornament kit", 1),
                ),
            ],
        }
    )
    assert dump[12006]["components"] == [[4151, 1], [12004, 1]]
    assert dump[26484]["components"] == [[12006, 1], [26421, 1]]


def test_a_recipe_makes_only_the_items_on_its_own_page():
    items = ITEMS + [
        item("Rope", "Rope", 954, tradeable=True),
        item("Ball of wool", "Ball of wool", 1759, tradeable=True),
        item("Rope (Cabin Fever)", "Rope", 7155),
        item("Crystal body (Iorwerth)", "Crystal body", 27721, sub="#Active"),
        item(
            "Crystal body (Iorwerth)", "Crystal body (inactive)", 27723, sub="#Inactive"
        ),
        item("Crystal of Iorwerth", "Crystal of Iorwerth", 23929),
    ]
    export = {
        "items": items,
        "recipes": [
            recipe("Rope", ("Ball of wool", 4)),
            recipe("Crystal body", ("Crystal armour seed", 3), ("Crystal shard", 150)),
            recipe(
                "Crystal body (Iorwerth)",
                ("Crystal body", 1),
                ("Crystal of Iorwerth", 1),
            ),
        ],
    }
    dump = components_dump(export)
    assert (
        7155 not in dump
    ), "a same-named quest copy on another page is not made by the recipe"
    assert dump[23975]["components"] == [[23956, 3], [23962, 150]]
    # The recolour's items keep the base name; its own page's recipe makes them.
    assert dump[27721]["components"] == [[23929, 1], [23975, 1]]
    assert dump[27723]["components"] == [[23929, 1], [23975, 1]]
