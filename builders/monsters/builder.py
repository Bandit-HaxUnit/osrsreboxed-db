"""
Author:  PH01L
Email:   phoil@osrsbox.com
Website: https://www.osrsbox.com

Description:
Program to invoke monster database generation process.

Copyright (c) 2021, PH01L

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
import argparse
import logging
from pathlib import Path

import config
from builders.base_builder import BaseBuilder
from builders.monsters import build_monster
from builders.monsters import variant_resolver

logger = logging.getLogger(__name__)


class Builder(BaseBuilder):
    """Monster-specific builder that extends BaseBuilder."""

    def _run_log_label(self) -> str:
        """Stable folder name (avoids ``__main__`` / ``main`` when run as ``-m``)."""
        return "monsters_database"

    def _load_data_files(self):
        """Load all monster-specific data files."""
        # Load the raw cache data that has been processed (this is ground truth)
        with open(Path(config.DATA_MONSTERS_PATH / "monsters-cache-data.json")) as f:
            self.all_monster_cache_data = json.load(f)

        # Load all monster data (from min JSON file)
        with open(Path(config.DOCS_PATH / "monsters-complete.json")) as f:
            self.all_db_monsters = json.load(f)

        # Load the monster wikitext file of page text
        with open(
            Path(config.DATA_MONSTERS_PATH / "monsters-wiki-page-text.json")
        ) as f:
            self.all_wikitext_raw = json.load(f)

        # Load the monster wikitext file of processed data
        with open(
            Path(config.DATA_MONSTERS_PATH / "monsters-wiki-page-text-processed.json")
        ) as f:
            self.all_wikitext_processed = json.load(f)

        # Every infobox variant that lists each NPC id, for the variant resolver
        self.variant_index = variant_resolver.build_index(self.all_wikitext_raw)

        # NPC ids the Wiki's infoboxes leave out, with the page each belongs to
        with open(Path(config.DATA_MONSTERS_PATH / "monsters-unlisted-ids.json")) as f:
            unlisted = json.load(f)["npcs"]
        for npc_id, page_name in variant_resolver.apply_unlisted_ids(
            self.variant_index, unlisted, self.all_wikitext_raw
        ).items():
            self.all_wikitext_processed[str(npc_id)] = [
                page_name,
                "",
                1,
                self.all_wikitext_raw[page_name],
            ]

        # Max hits for ids whose infobox gives no usable number
        with open(
            Path(config.DATA_MONSTERS_PATH / "monsters-max-hit-corrections.json")
        ) as f:
            self.max_hit_corrections = json.load(f)["npcs"]

        # Load schema data
        with open(Path(config.DATA_SCHEMAS_PATH / "schema-monsters.json")) as f:
            self.schema_data = json.load(f)

        # Reviewed supplemental page captures ({{Infobox NPC}} cache monsters)
        from scripts.monsters import supplemental_pages

        self.supplemental_pages = supplemental_pages.load_pages()

        # Initialize a list of known monsters
        self.known_monsters = []

    def _get_entity_id_list(self):
        """Get list of monster IDs from cache data."""
        return self.all_monster_cache_data

    def _should_skip_entity(self, monster_id):
        """Check if monster should be skipped."""
        # No skipping logic for monsters
        return False

    def _build_entity(self, monster_id):
        """Build a single monster."""
        return build_monster.BuildMonster(
            monster_id=monster_id,
            all_monster_cache_data=self.all_monster_cache_data,
            all_db_monsters=self.all_db_monsters,
            all_wikitext_raw=self.all_wikitext_raw,
            all_wikitext_processed=self.all_wikitext_processed,
            schema_data=self.schema_data,
            known_monsters=self.known_monsters,
            verbose=self.verbose,
            variant_index=self.variant_index,
            supplemental_pages=self.supplemental_pages,
            max_hit_corrections=self.max_hit_corrections,
        )

    def _process_built_entity(self, builder, monster_id):
        """Process a built monster."""
        status, message = builder.preprocessing()
        if status:
            ambiguous = "ambiguous" in (builder.variant_reason or "")
            if builder.variant_reason and (
                builder.resolved_page_name is None or ambiguous
            ):
                # Unresolved NPCs keep the version chosen before the resolver ran; ambiguous
                # ones use the first variant with the cache's stats. Both are logged.
                logger.info(
                    "Variant not resolved for monster %s (%s): %s",
                    monster_id,
                    builder.monster_name,
                    builder.variant_reason,
                )
            builder.populate_monster()
            known_monster = builder.check_duplicate_monster()
            self.known_monsters.append(known_monster)

            if self.compare:
                builder.compare_new_vs_old_monster()
            if self.export:
                builder.export_monster_to_json()
            if self.validate:
                builder.validate_monster()
        else:
            logger.warning("%s", message)

    def _process_built_entity_test(self, builder, monster_id):
        """Process a built monster in test mode."""
        status, message = builder.preprocessing()
        if status:
            builder.populate_monster()
            known_monster = builder.check_duplicate_monster()
            self.known_monsters.append(known_monster)
            builder.validate_monster()
        else:
            logger.warning("%s", message)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build monster database.")
    parser.add_argument(
        "--verbose",
        default=False,
        action="store_true",
        help="Enable verbose output.",
    )
    parser.add_argument(
        "--compare",
        default=False,
        action="store_true",
        help="Compare new vs old monster data.",
    )
    parser.add_argument(
        "--export",
        default=False,
        action="store_true",
        help="Export monster data to JSON files.",
    )
    parser.add_argument(
        "--validate",
        default=False,
        action="store_true",
        help="Validate monsters against schema.",
    )
    parser.add_argument(
        "--test",
        default=False,
        action="store_true",
        help="Run in test mode (validation only).",
    )
    args = parser.parse_args()

    builder = Builder(
        verbose=args.verbose,
        compare=args.compare,
        export=args.export,
        validate=args.validate,
    )
    if args.test:
        builder.test()
    else:
        builder.run()
