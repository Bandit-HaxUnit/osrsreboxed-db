"""Regression checks for Rag and Bone Man II's bone drops.

The update of 18 November 2026 made every Rag and Bone Man II bone a guaranteed drop,
up from 1/4, and the Wiki's monster pages list them with ``rarity=Always`` since. The
pages were cached before that edit, so the export gave each bone a quarter chance.
"""

import json
from pathlib import Path

import pytest

import config

RAG_AND_BONE_MAN_II = "quest_ragandboneman2"


def _rag_and_bone_man_ii_rows(table):
    return [
        entry
        for part in ("entries", "tertiary")
        for entry in table.get(part, [])
        if any(RAG_AND_BONE_MAN_II in note for note in entry.get("notes", []))
    ]


@pytest.fixture(scope="module")
def tables():
    path = Path(config.DOCS_DROPS_PATH / "npc-drops.json")
    return json.loads(path.read_text(encoding="utf-8"))["tables"]


@pytest.mark.parametrize(
    "table_id, item_id",
    [
        ("wolf", 7830),  # Wolf bone
        ("bat", 7833),  # Bat wing
        ("a_corpse", 7863),  # Zombie bone, on the main table
        ("zombie_drop_table24", 7863),  # Zombie bone
        ("zombie_pirate_harmony_island", 7863),  # Zombie bone, no footnote on the page
        ("fire_giant", 7872),  # Fire giant bone
        ("desert_wolf", 7830),  # Wolf bone, under the page's Tertiary heading now
    ],
)
def test_bone_is_a_guaranteed_drop(tables, table_id, item_id):
    rows = _rag_and_bone_man_ii_rows(tables[table_id])
    assert [row["item_id"] for row in rows] == [item_id]
    row = rows[0]
    assert row.get("always") is True or (
        row.get("weight") == row.get("out_of") == 1 and row.get("rarity") == 1.0
    ), row


def test_every_zombie_bone_row_needs_the_quest(tables):
    ungated = [
        table_id
        for table_id, table in tables.items()
        for part in ("entries", "tertiary")
        for entry in table.get(part, [])
        if entry.get("item_id") == 7863
        and entry not in _rag_and_bone_man_ii_rows(table)
    ]
    assert ungated == []


def test_no_bone_keeps_the_old_quarter_chance(tables):
    quarter = sorted(
        table_id
        for table_id, table in tables.items()
        for row in _rag_and_bone_man_ii_rows(table)
        if row.get("rarity") == 0.25
    )
    # These three pages still list rarity=1/4 on the Wiki (fetched 2026-12-20); they
    # follow the page until the Wiki corrects them.
    assert quarter == [
        "bloodthirsty_basilisk",
        "bloodthirsty_basilisk_sentinel",
        "giant_rat_drop_table26",
    ]
