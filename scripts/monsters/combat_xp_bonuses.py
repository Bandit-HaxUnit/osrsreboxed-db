"""Export the combat XP bonuses the Wiki sets by hand, keyed by NPC ID.

The Wiki's Combat page gives a formula for the bonus a monster gives to combat
XP, and says that some monsters have "manually defined experience bonuses that
ignore the formula". This export holds those: the infobox ``xpbonus`` values
that the formula does not give. TSPS computes the formula at runtime from each
NPC's stats and puts these values over it (``NPC.getCombatXpMultiplier`` and
``docs/combat-xp-bonus.md`` in RSPSApp/tsps), so a change to the formula or to
the rules here needs the same change there.

Input: every ``{{Infobox Monster}}`` version in the cached monster page text,
read as the Wiki's ``infobox_monster`` bucket reads it, and the generated
``docs/monsters-complete.json``. An NPC ID is written when all its versions
give one value and

- the formula on the stats of any of those versions gives another value, or
  cannot be computed because a stat is missing, or
- the value is not 0 and the generated monster data has no stats for the ID,
  so the formula would give 0% there.

An ID whose versions give different values is left to the formula, which
follows each version's stats. ``hist`` and ``beta`` IDs are skipped, and
``EXCEPTIONS`` replaces the infobox where another source gives the value.
Each row names the ID's first version, by page title and then by its order
on the page.
"""

import argparse
import json
import math
import re
from pathlib import Path

import mwparserfromhell

import config

PAGES = config.DATA_MONSTERS_PATH / "monsters-wiki-page-text.json"
MONSTERS = config.DOCS_PATH / "monsters-complete.json"

# The infobox fields the export reads, under the bucket's names; the stats in
# the order ``formula_bonus`` takes them.
FIELDS = {
    "experience_bonus": "xpbonus",
    "attack_level": "att",
    "strength_level": "str",
    "defence_level": "def",
    "hitpoints": "hitpoints",
    "stab_defence_bonus": "dstab",
    "slash_defence_bonus": "dslash",
    "crush_defence_bonus": "dcrush",
    "attack_bonus": "attbns",
    "strength_bonus": "strbns",
}

# The same stats in the generated monster data.
MONSTER_STATS = (
    "attack_level",
    "strength_level",
    "defence_level",
    "hitpoints",
    "defence_stab",
    "defence_slash",
    "defence_crush",
    "attack_bonus",
    "strength_bonus",
)

# Values from other sources: the bonus in percent, or None to leave the ID to
# the formula.
EXCEPTIONS = {
    # Zebak (Normal): the Wiki gives +62.5%, the formula +55%. rsprox 14
    # (revision 223, Tombs of Amascut Entry Mode) shows x1.55 on 450 damage.
    11730: {
        "bonus": None,
        "source": "rsprox 14 (revision 223), ticks 355-542: x1.55; "
        "the Wiki gives +62.5%",
    },
    # The Great Olm's head and claws leave the value blank, and the Combat
    # page names the Olm as a monster without the bonus.
    **{
        npc_id: {
            "bonus": 0,
            "source": "Combat (revision 15419318): "
            "Great Olm gives no bonus experience",
        }
        for npc_id in (7550, 7551, 7552, 7553, 7554, 7555)
    },
    # Ice demon: the Wiki gives 7584 to Normal (+2.5%) and 7585 to Challenge
    # Mode (+7.5%), but TSPS fights 7585 in both modes. It keeps the formula,
    # which gives Normal's +2.5%, and the TSPS plugin sets Challenge Mode's.
    7585: {
        "bonus": None,
        "source": "TSPS fights 7585 in both modes; "
        "IceDemon.ChambersOfXeric.js sets Challenge Mode's +7.5%",
    },
}

# The cache's names for IDs whose infobox calls them otherwise, so the name
# guard of TSPS's loader passes: Ocellus' second phase.
CACHE_NAMES = {16675: "null", 16676: "<col=00ffff>The Blade</col>"}

# The Chambers of Xeric monsters TSPS gives their own stats, so the formula
# has them whatever the generated monster data holds. Keep in step with
# ``MONSTERS`` in TSPS's
# server/plugins/minigames/cox/Monsters.ChambersOfXeric.js.
TSPS_STATTED_IDS = frozenset(
    (7525, 7526, 7527, 7528, 7529, 7530, 7531, 7532, 7533, 7538, 7539, 7540)
    + (7541, 7542, 7543, 7544, 7545, 7548, 7549, 7550, 7551, 7552, 7553, 7554)
    + (7555, 7559, 7560, 7561, 7562, 7563, 7565, 7566, 7567, 7568, 7569, 7570)
    + (7571, 7572, 7573, 7574, 7584, 7585, 7604, 7605, 7606)
)

MARKUP = (
    mwparserfromhell.nodes.Comment,
    mwparserfromhell.nodes.Tag,
    mwparserfromhell.nodes.Template,
)


def plain(value):
    """A field's text without comments, tags or templates (citations)."""
    code = mwparserfromhell.parse(str(value))
    for node in code.filter(recursive=False):
        if isinstance(node, MARKUP):
            code.remove(node)
    return str(code).strip()


def number(value):
    """A field's number, or None where the field holds none."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(result):
        return None
    return int(result) if result.is_integer() else result


def infobox_rows(page, text):
    """One row per version of every Infobox Monster on a page."""
    rows = []
    for template in mwparserfromhell.parse(text).filter_templates():
        if str(template.name).strip().lower() != "infobox monster":
            continue
        params = {
            str(param.name).strip(): plain(param.value) for param in template.params
        }
        count = 0
        while f"version{count + 1}" in params:
            count += 1
        for suffix in [str(version) for version in range(1, count + 1)] or [""]:

            def value(field):
                return params.get(field + suffix) or params.get(field) or None

            # The bucket's subpage name, as the infobox sets it.
            sub = (
                (suffix and params.get("bucketname" + suffix))
                or params.get("bucketname")
                or (suffix and params.get("version" + suffix))
            )
            row = {
                "page": f"{page}#{sub}" if sub else page,
                # A blank name is the page's, as on the Wiki.
                "name": value("name") or page,
                "ids": [part.strip() for part in (value("id") or "").split(",")],
            }
            for field, infobox_field in FIELDS.items():
                row[field] = number(value(infobox_field))
            rows.append(row)
    return rows


def formula_bonus(row):
    """The Combat page's bonus in percent on a row's stats, or None without them.

    Keep in step with TSPS's ``NPC.getCombatXpMultiplier``: hitpoints count up
    to 2,000, and a result below 0% is 0%.
    """
    stats = [row.get(field) for field in FIELDS if field != "experience_bonus"]
    if None in stats:
        return None
    attack, strength, defence, hitpoints, stab, slash, crush, att, str_ = stats
    average_level = (attack + strength + defence + min(hitpoints, 2000)) // 4
    average_defence = (stab + slash + crush) // 3
    steps = 39 * average_level * (average_defence + str_ + att) // 200000
    return max(0, steps) * 2.5


def without_stats(monster):
    """Whether the generated monster data gives the formula only zeros."""
    return not monster or not any(
        isinstance(monster.get(field), (int, float)) and monster[field]
        for field in MONSTER_STATS
    )


def hand_set_bonuses(rows, monsters, statted=TSPS_STATTED_IDS):
    """The exported NPCs, and the IDs whose versions give different values."""
    versions = {}
    for row in rows:
        value = row["experience_bonus"]
        formula = formula_bonus(row)
        hand_set = value is not None and formula != value
        for npc_id in row["ids"]:
            if re.fullmatch(r"[0-9]+", npc_id):
                versions.setdefault(int(npc_id), []).append((row, hand_set))
    npcs = {}
    disagreeing = []
    for npc_id in sorted(versions):
        entries = versions[npc_id]
        row = entries[0][0]
        entry = {"name": CACHE_NAMES.get(npc_id, row["name"]), "page": row["page"]}
        values = {version["experience_bonus"] for version, _ in entries}
        if npc_id in EXCEPTIONS:
            if EXCEPTIONS[npc_id]["bonus"] is not None:
                npcs[str(npc_id)] = {**entry, **EXCEPTIONS[npc_id]}
            continue
        if len(values) > 1:
            disagreeing.append(npc_id)
            continue
        (value,) = values
        if value is None:
            continue
        no_stats = without_stats(monsters.get(str(npc_id))) and npc_id not in statted
        if any(hand_set for _, hand_set in entries) or (value != 0 and no_stats):
            npcs[str(npc_id)] = {**entry, "bonus": value}
    return npcs, disagreeing


def build_combat_xp_bonuses(pages=None, monsters=None):
    pages = pages or json.loads(PAGES.read_text(encoding="utf-8"))
    monsters = monsters or json.loads(MONSTERS.read_text(encoding="utf-8"))
    rows = [row for page in sorted(pages) for row in infobox_rows(page, pages[page])]
    npcs, disagreeing = hand_set_bonuses(rows, monsters)
    return {"schema_version": 1, "npcs": npcs}, disagreeing


def render(data):
    """The export with one NPC per line, the layout TSPS keeps."""
    lines = [
        f"    {json.dumps(npc_id)}: "
        + json.dumps(entry, ensure_ascii=False, separators=(",", ":"))
        for npc_id, entry in data["npcs"].items()
    ]
    return (
        f'{{\n  "schema_version": {data["schema_version"]},\n  "npcs": {{\n'
        + ",\n".join(lines)
        + "\n  }\n}\n"
    )


def export_combat_xp_bonuses(output):
    data, disagreeing = build_combat_xp_bonuses()
    with Path(output).open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(render(data))
    return len(data["npcs"]), disagreeing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=config.DOCS_PATH / "npc-combat-xp-bonuses.json"
    )
    args = parser.parse_args()
    count, disagreeing = export_combat_xp_bonuses(args.output)
    print(f"Exported {count} NPC combat XP bonuses.")
    print(
        "Left to the formula, as their versions give different values: "
        + ", ".join(map(str, disagreeing))
        + "."
    )
