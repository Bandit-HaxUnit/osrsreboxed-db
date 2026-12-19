"""Recorded stock replaces a Wiki StoreLine figure only while the Wiki still has it."""

import json

import pytest

import config
from scripts.shops import shop_owners, shops_items

SLAYER = "Slayer Equipment (shop)"
SOURCE = {"recording": "243/921204", "line": 27474, "inventory": "slayershop"}


@pytest.fixture
def shop_export(tmp_path, monkeypatch):
    data = tmp_path / "data"
    docs = tmp_path / "docs"
    package = tmp_path / "package"
    data.mkdir()
    docs.mkdir()
    raw = {
        SLAYER: {
            "shop_info": {"currency": "coins"},
            "items": [
                {"id": 4155, "type": "item", "stock": 50, "restock_time": 100, "currency": "coins"},
                {"id": 4156, "type": "item", "stock": 100, "restock_time": 100, "currency": "coins"},
            ],
        }
    }
    (data / "shops-raw.json").write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(config, "DATA_SHOPS_PATH", data)
    monkeypatch.setattr(config, "DOCS_PATH", docs)
    monkeypatch.setattr(config, "PACKAGE_PATH", package)
    monkeypatch.setattr(shop_owners, "load", lambda: {})
    monkeypatch.setattr(shop_owners, "load_npc_options", lambda: {})
    return data, docs


def write_recorded(data, row):
    (data / "shop-stock-recordings.json").write_text(
        json.dumps({SLAYER: {"4156": row}}), encoding="utf-8"
    )


def test_recorded_stock_replaces_only_its_row_and_repeats_identically(shop_export):
    data, docs = shop_export
    write_recorded(data, {"stock": 50, "wiki_stock": 100, "sources": [SOURCE]})
    shops_items.process()
    first = (docs / "shops-items-by-shop.json").read_bytes()
    items = json.loads(first)[SLAYER]["items"]
    assert items == [
        {"id": 4155, "stock": 50, "restock_time": 100},
        {"id": 4156, "stock": 50, "restock_time": 100},
    ]
    shops_items.process()
    assert (docs / "shops-items-by-shop.json").read_bytes() == first


def test_a_changed_wiki_figure_stops_the_dump(shop_export):
    data, _ = shop_export
    write_recorded(data, {"stock": 50, "wiki_stock": 75, "sources": [SOURCE]})
    with pytest.raises(ValueError, match="Stale recorded shop stock"):
        shops_items.process()


@pytest.mark.parametrize(
    "row",
    [
        {"stock": 50, "wiki_stock": 100, "sources": []},
        {"stock": 100, "wiki_stock": 100, "sources": [SOURCE]},
        {"stock": "50", "wiki_stock": 100, "sources": [SOURCE]},
        {"stock": 50, "wiki_stock": 100, "sources": [{**SOURCE, "recording": "921204"}]},
        {"stock": 50, "wiki_stock": 100, "sources": [SOURCE], "note": "x"},
    ],
)
def test_rows_without_a_recorded_source_are_rejected(shop_export, row):
    data, _ = shop_export
    write_recorded(data, row)
    with pytest.raises(ValueError):
        shops_items.process()


def test_committed_mirror_shield_stock_is_the_recorded_50():
    shops = json.loads(
        (config.DOCS_PATH / "shops-items-by-shop.json").read_text(encoding="utf-8")
    )
    stock = {item["id"]: item["stock"] for item in shops[SLAYER]["items"]}
    assert stock[4156] == 50
    recorded = json.loads(
        (config.DATA_SHOPS_PATH / "shop-stock-recordings.json").read_text(
            encoding="utf-8"
        )
    )
    assert recorded[SLAYER]["4156"]["stock"] == 50
    assert len(recorded[SLAYER]["4156"]["sources"]) == 3
