"""Rick (Wizards' Tower) sells escape crystals for 10,000 coins.

The Wiki changed the price from 75,000 with the "Quest Month Kick Off, TFA Tweaks & More"
update (2026-11-03; Transcript:Rick (Wizards' Tower) revision 15392353). The cached
transcript must be that revision or later, so the old price cannot come back.
"""

import json

import config

PAGE = "Transcript:Rick (Wizards' Tower)"


def test_cached_transcript_is_the_post_update_revision():
    pages = json.loads(
        (config.DATA_PATH / "dialogues" / "wiki-pages.json").read_text(encoding="utf-8")
    )
    assert pages[PAGE]["revision"] >= 15392353
    assert "75000" not in pages[PAGE]["wikitext"]
    assert "75,000" not in pages[PAGE]["wikitext"]


def test_export_quotes_the_current_price():
    record = json.loads(
        (config.DOCS_PATH / "npc-dialogues.json").read_text(encoding="utf-8")
    )["Rick (Wizards' Tower)"]
    text = json.dumps(record, ensure_ascii=False)
    assert "75000" not in text and "75,000" not in text
    assert "Buy an escape crystal for 10000 coins?" in text
    assert "They cost 10000 gold each!" in text
    assert "They cost 10000 coins each." in text
    authoring = json.loads(
        (config.DATA_PATH / "dialogues" / "authoring-index.json").read_text(
            encoding="utf-8"
        )
    )
    assert authoring[PAGE]["source"]["revision"] == 15392353
