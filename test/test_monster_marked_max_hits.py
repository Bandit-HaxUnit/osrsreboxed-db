import json

import pytest

import config
from builders.monsters import infobox_cleaner
from builders.monsters import variant_resolver as vr
from builders.monsters.build_monster import BuildMonster
from builders.monsters.builder import Builder
from scripts.monsters import supplemental_pages


@pytest.mark.parametrize(
    "value, expected",
    [
        ("10?", 10),  # Skeleton (Stronghold of Security): the Wiki is not certain
        ("20+", 20),  # Padulah: a lower bound
        ("87+ (standard), 30 (slam)", 87),  # Vampyre Snail
        ("17x2 (default), 26x2 (empowered)", 17),  # Alchemical Hydra: one hitsplat
        ("12\u00d72 ([[Ranged]])", 12),
        ("12+12 (standard), 3+3 ([[Protect from Missiles]])", 12),  # Fragment of Seren
        ("50/60 ([[Melee]]), 33/39 ([[Ranged]] and [[Magic]])", 50),  # The Nightmare
        ("148&thinsp;{{efn|The damage roll}}", 148),  # TzKal-Zuk
        ("Varies", None),
        ("? (melee), 80 (lightning)", None),
        ("115% of targeted player's max hit", None),
        ("6-5,(11 total)", None),
    ],
)
def test_max_hit_reads_the_number_of_a_marked_value(value, expected):
    assert infobox_cleaner.max_hit(value) == expected


PAGE = {
    "Zombie (Invasion)": "{{Infobox Monster|version1=Melee|version2=Ranged|combat=82|hitpoints=75"
    "|att=73|def=68|str=72|mage=1|range1=1|range2=72|id1=10|id2=11}}"
}


def test_an_unlisted_id_gets_the_variant_its_cache_stats_match():
    index = vr.build_index(PAGE)
    pages = vr.apply_unlisted_ids(
        index, {"12": {"page": "Zombie (Invasion)", "source": "fixture"}}, PAGE
    )
    assert pages == {12: "Zombie (Invasion)"}
    ranged = (82.0, 75.0, 73.0, 68.0, 72.0, 72.0, 1.0)
    variant, _ = vr.resolve(12, "Zombie", ranged, index, PAGE)
    assert variant.version_name == "Ranged"


def test_a_correction_the_wiki_has_caught_up_with_is_an_error():
    with pytest.raises(ValueError, match="remove its correction"):
        vr.apply_unlisted_ids(
            vr.build_index(PAGE), {"10": {"page": "Zombie (Invasion)"}}, PAGE
        )


def fixture_monster(max_hit, corrections):
    monster = BuildMonster.__new__(BuildMonster)
    monster.monster_id = "10"
    monster.monster_dict = {"max_hit": max_hit}
    monster.max_hit_corrections = corrections
    monster.apply_max_hit_correction()
    return monster.monster_dict["max_hit"]


def test_a_max_hit_correction_only_fills_a_gap():
    corrections = {"10": {"max_hit": 8, "source": "fixture"}}
    assert fixture_monster(None, corrections) == 8
    assert fixture_monster(None, {}) is None
    with pytest.raises(ValueError, match="remove its correction"):
        fixture_monster(9, corrections)


def test_stale_correction_fails_export_and_validation(monkeypatch, tmp_path, caplog):
    # Use the tracked Padulah inputs without requiring a generated Wiki index.
    def record(filename, key):
        path = config.DATA_MONSTERS_PATH / filename
        return json.loads(path.read_text(encoding="utf-8"))[key]

    page = record("monsters-wiki-page-text.json", "Padulah")
    inputs = {
        "monsters-cache-data.json": {"5263": record("monsters-cache-data.json", "5263")},
        "monsters-wiki-page-text.json": {"Padulah": page},
        "monsters-wiki-page-text-processed.json": {"5263": ["Padulah", "", 1, page]},
        "monsters-unlisted-ids.json": {"npcs": {}},
        "monsters-max-hit-corrections.json": {
            "npcs": {"5263": {"max_hit": 19, "source": "stale"}}
        },
    }
    for filename, data in inputs.items():
        (tmp_path / filename).write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(supplemental_pages, "load_pages", lambda: {})
    monkeypatch.setattr(config, "DATA_MONSTERS_PATH", tmp_path)
    builder = Builder(export=True)
    monkeypatch.setattr(config, "DOCS_PATH", tmp_path)

    for build in (builder.run, builder.test):
        caplog.clear()
        with pytest.raises(SystemExit) as result:
            build()
        assert "NPC 5263 has max hit" in caplog.text
        assert result.value.code == 1


def test_the_export_carries_the_max_hit_corrections():
    exported = json.loads(
        (config.DOCS_PATH / "monsters-complete.json").read_text(encoding="utf-8")
    )
    expected = {"11492": 22, "11493": 22, "12879": 11, "14407": 8, "14408": 8}
    assert {key: exported[key]["max_hit"] for key in expected} == expected


def test_the_export_carries_the_marked_and_unlisted_max_hits():
    exported = json.loads(
        (config.DOCS_PATH / "monsters-complete.json").read_text(encoding="utf-8")
    )
    for npc_id in range(2520, 2527):
        assert exported[str(npc_id)]["max_hit"] == 10
    for npc_id, styles in {
        12737: ["ranged"],
        12756: ["crush"],
        12759: ["crush"],
        12760: ["ranged"],
        12762: ["ranged"],
    }.items():
        row = exported[str(npc_id)]
        assert (row["combat_level"], row["hitpoints"], row["max_hit"]) == (82, 75, 8)
        assert row["attack_type"] == styles
