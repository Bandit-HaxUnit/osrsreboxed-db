"""Regression checks for the refreshed Wiki pages whose combat XP bonus changed.

The Wiki has set the bonuses of the Gnome Archer, Driver and Mage, Bork and the Smorks
since their pages were cached.
"""

import json

import mwparserfromhell
import pytest

import config


@pytest.fixture(scope="module")
def pages():
    path = config.DATA_MONSTERS_PATH / "monsters-wiki-page-text.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "title, xpbonus",
    [
        ("Gnome Archer", "-100"),
        ("Gnome Driver", "-100"),
        ("Gnome Mage", "-100"),
        ("Bork", "75"),
        ("The Smorks", "42.5"),
    ],
)
def test_cached_page_has_the_wikis_current_xp_bonus(pages, title, xpbonus):
    (infobox,) = [
        template
        for template in mwparserfromhell.parse(pages[title]).filter_templates()
        if template.name.strip().lower() == "infobox monster"
    ]
    assert infobox.get("xpbonus").value.strip() == xpbonus
