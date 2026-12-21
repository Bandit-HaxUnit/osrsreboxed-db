"""
Description:
Program to generate the OSRS untradeable item component JSON dump.

An untradeable item that is made from other items is worth what it is made of:
live's death fees value an Abyssal tentacle as its whip and Kraken tentacle, and
Ferocious gloves as their Hydra leather. This dump gives, for every untradeable
item ID, what it is made of:

- ``recipe``: the materials of the wiki's ``recipe`` bucket row whose output is
  the item (an Emberlight is a Tormented synapse and an Arclight);
- ``base``: for a used or degraded version of an item whose new version is
  tradeable (Blue Moon tassets#Used), that tradeable version;
- ``version``: for another version of an item on the same wiki page, with no
  recipe of its own (Ring of suffering (ri), a charged or recoil form), the
  version that has one. A broken or mangled version gets none.

Each component is ``[item_id, quantity]``. A component may be untradeable itself
(an Arclight is a Darklight and Ancient shards); a consumer follows it through
this dump. A recipe whose output is one of its own materials (charging an
item) is left out, and so is a recipe with a material whose name matches no
item.

The items come from the ``infobox_item`` bucket (``tradeable`` is a boolean
there: present means yes). A material's name takes the item of that name,
preferring a tradeable version and then the lowest ID. An output with several
recipes takes the first in a fixed order (fewest untradeable materials, so a
crystal body is its seeds rather than a recoloured body; then fewest materials;
then the material IDs), so a dump is reproducible.

``--save-export`` keeps the raw bucket rows, and ``--from-export`` rebuilds the
dump from such a file without the network.

Usage:
    python -m scripts.components.update
    python -m scripts.components.update --save-export /tmp/components-bucket.json
    python -m scripts.components.update --from-export /tmp/components-bucket.json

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

import argparse
import json
import logging
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests

import config
from builders.run_log import begin_run

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

WIKI_API_URL = "https://oldschool.runescape.wiki/api.php"
# A generic agent: this export sends no name or contact address.
HEADERS = {"User-Agent": "osrsreboxed-db untradeable-components export"}
BUCKET_PAGE = 5000
MAX_ATTEMPTS = 5

# A broken or mangled version is not worth the item it was.
SKIPPED_FORMS = re.compile(r"\((?:broken|mangled)\)", re.IGNORECASE)

RECIPE_FIELDS = ["page_name", "page_name_sub", "production_json"]
ITEM_FIELDS = ["page_name", "page_name_sub", "item_name", "item_id", "tradeable"]


def wiki_json(session: requests.Session, params: Dict[str, str]) -> dict:
    """A wiki API query, retried with backoff on network errors and non-JSON replies."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.get(
                WIKI_API_URL,
                headers=HEADERS,
                params={"format": "json", **params},
                timeout=60,
            )
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as error:
            if attempt == MAX_ATTEMPTS:
                raise
            logger.warning("Wiki request failed (%s), retrying", error)
            time.sleep(2**attempt)
    return {}


def bucket_rows(
    session: requests.Session, bucket: str, fields: List[str]
) -> List[dict]:
    """Every row of a wiki bucket, ``BUCKET_PAGE`` at a time."""
    select = ",".join(f"'{field}'" for field in fields)
    rows: List[dict] = []
    offset = 0
    while True:
        query = (
            f"bucket('{bucket}').select({select})"
            f".limit({BUCKET_PAGE}).offset({offset}).run()"
        )
        reply = wiki_json(session, {"action": "bucket", "query": query})
        if "error" in reply:
            raise RuntimeError(f"bucket {bucket}: {reply['error']}")
        page = reply.get("bucket", [])
        rows.extend(page)
        if len(page) < BUCKET_PAGE:
            return rows
        offset += BUCKET_PAGE


def fetch_export() -> dict:
    """The raw ``recipe`` and ``infobox_item`` rows."""
    session = requests.Session()
    recipes = bucket_rows(session, "recipe", RECIPE_FIELDS)
    items = bucket_rows(session, "infobox_item", ITEM_FIELDS)
    logger.info("Fetched %d recipe rows and %d item rows", len(recipes), len(items))
    return {"recipes": recipes, "items": items}


def item_ids(row: dict) -> List[int]:
    ids = []
    for value in row.get("item_id") or []:
        try:
            ids.append(int(value))
        except (TypeError, ValueError):
            continue
    return ids


def is_tradeable(row: dict) -> bool:
    """A bucket boolean: the field is there (as "") when it is true."""
    return "tradeable" in row


class Items:
    """The ``infobox_item`` rows, by ID and by name."""

    def __init__(self, rows: List[dict]):
        self.name: Dict[int, str] = {}
        self.tradeable: Dict[int, bool] = {}
        self.page: Dict[int, str] = {}
        self.by_name: Dict[str, List[Tuple[bool, int, str]]] = {}
        self.by_page: Dict[str, List[Tuple[str, bool, int]]] = {}
        for row in rows:
            name = row.get("item_name")
            if not name:
                continue
            tradeable = is_tradeable(row)
            for item_id in item_ids(row):
                if item_id in self.name:
                    continue
                self.name[item_id] = name
                self.tradeable[item_id] = tradeable
                self.page[item_id] = row["page_name"]
                self.by_name.setdefault(name.lower(), []).append(
                    (tradeable, item_id, row["page_name"])
                )
                self.by_page.setdefault(row["page_name"], []).append(
                    (name, tradeable, item_id)
                )

    def resolve(self, name: str) -> Optional[int]:
        """
        The item a material name means: one on the page of that name first (an Abyssal
        tentacle is 12006, not a minigame or event copy on a qualified page), then a
        tradeable one, then the lowest ID.
        """
        key = name.strip().lower()
        candidates = self.by_name.get(key)
        if not candidates:
            return None
        best = min(
            candidates,
            key=lambda entry: (entry[2].lower() != key, not entry[0], entry[1]),
        )
        return best[1]

    def recipe_targets(self, page: str, output: str) -> List[int]:
        """
        The untradeable items a recipe row on ``page`` makes: those on that page named
        ``output``; or, when none is and the output is the page's own name (a recolour
        whose items keep the base name, as Crystal body (Iorwerth) does), every
        untradeable on the page but a broken or mangled one. A same-named item on
        another page (Shark in My Arm's Big Adventure) is not made by it.
        """
        entries = self.by_page.get(page, [])
        key = output.strip().lower()
        named = [i for n, t, i in entries if not t and n.lower() == key]
        if named or key != page.lower():
            return sorted(named)
        return sorted(i for n, t, i in entries if not t and not SKIPPED_FORMS.search(n))

    def tradeable_base(self, item_id: int) -> Optional[int]:
        """The tradeable version of the same name on the same page, for a used or degraded one."""
        name = self.name[item_id]
        bases = [
            other
            for other_name, tradeable, other in self.by_page.get(self.page[item_id], [])
            if tradeable and other_name == name
        ]
        return min(bases) if bases else None


def recipe_of(row: dict) -> Optional[Tuple[str, List[Tuple[str, int]]]]:
    """(output name, [(material name, quantity)]) of a ``recipe`` row, or None."""
    try:
        production = json.loads(row.get("production_json") or "")
    except ValueError:
        return None
    output = (production.get("output") or {}).get("name")
    if not output:
        return None
    materials = []
    for material in production.get("materials") or []:
        name = material.get("name")
        if not name:
            continue
        try:
            quantity = int(str(material.get("quantity", "1")).replace(",", ""))
        except ValueError:
            quantity = 1
        materials.append((name, max(1, quantity)))
    return output, materials


def components_dump(export: dict) -> Dict[int, dict]:
    """Untradeable item ID -> {name, source, components}."""
    items = Items(export["items"])
    dump: Dict[int, dict] = {}

    recipes: Dict[Tuple[str, str], List[List[Tuple[int, int]]]] = {}
    for row in export["recipes"]:
        parsed = recipe_of(row)
        if parsed is None:
            continue
        output, materials = parsed
        resolved = []
        for name, quantity in materials:
            item_id = items.resolve(name)
            if item_id is None:
                break
            resolved.append((item_id, quantity))
        else:
            resolved.sort()
        if (
            len(resolved) != len(materials)
            or not resolved
            or any(
                items.name.get(item_id, "").lower() == output.strip().lower()
                for item_id, _ in resolved
            )
        ):
            continue
        key = (row["page_name"], output.strip().lower())
        recipes.setdefault(key, []).append(resolved)

    def rank(option):
        untradeable = sum(1 for item_id, _ in option if not items.tradeable[item_id])
        return (untradeable, len(option), option)

    for (page, output), options in sorted(recipes.items()):
        chosen = min(options, key=rank)
        for item_id in items.recipe_targets(page, output):
            dump[item_id] = {
                "name": items.name[item_id],
                "source": "recipe",
                "components": [list(component) for component in chosen],
            }

    for item_id in sorted(items.name):
        if items.tradeable[item_id] or item_id in dump:
            continue
        base = items.tradeable_base(item_id)
        if base is not None:
            dump[item_id] = {
                "name": items.name[item_id],
                "source": "base",
                "components": [[base, 1]],
            }

    for item_id in sorted(items.name):
        name = items.name[item_id]
        if items.tradeable[item_id] or item_id in dump or SKIPPED_FORMS.search(name):
            continue
        siblings = [
            other
            for _, _, other in items.by_page.get(items.page[item_id], [])
            if other in dump and dump[other]["source"] != "version"
        ]
        if siblings:
            dump[item_id] = {
                "name": name,
                "source": "version",
                "components": [[min(siblings), 1]],
            }
    return dict(sorted(dump.items()))


def write_dump(dump: Dict[int, dict], out_file: Path) -> None:
    """One item per line, so a wiki edit shows as a one-line diff."""
    lines = [
        f"{json.dumps(str(item_id))}:{json.dumps(entry, ensure_ascii=False, separators=(',', ':'))}"
        for item_id, entry in dump.items()
    ]
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")


def generate(
    out_file: Path,
    from_export: Optional[Path] = None,
    save_export: Optional[Path] = None,
) -> None:
    """Fetch (or read) the wiki rows and write the component dump."""
    if from_export is not None:
        export = json.loads(from_export.read_text(encoding="utf-8"))
    else:
        export = fetch_export()
    if save_export is not None:
        save_export.parent.mkdir(parents=True, exist_ok=True)
        save_export.write_text(json.dumps(export, ensure_ascii=False), encoding="utf-8")

    dump = components_dump(export)
    write_dump(dump, out_file)
    logger.info("Wrote %d untradeable items to %s", len(dump), out_file)


def main():
    parser = argparse.ArgumentParser(
        description="Generate the OSRS untradeable item component JSON dump."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=config.DOCS_UNTRADEABLE_COMPONENTS_FILE,
        help="File to write the dump to.",
    )
    parser.add_argument(
        "--from-export",
        type=Path,
        default=None,
        help="Build from saved bucket rows instead of fetching them.",
    )
    parser.add_argument(
        "--save-export",
        type=Path,
        default=None,
        help="Also write the raw bucket rows to this file.",
    )
    args = parser.parse_args()

    begin_run("scripts_components_update")
    generate(
        out_file=args.out, from_export=args.from_export, save_export=args.save_export
    )


if __name__ == "__main__":
    main()
