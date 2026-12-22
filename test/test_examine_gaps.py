import hashlib

import pytest

from scripts.examines import gaps


def test_only_missing_ids_are_exported_in_numeric_order(tmp_path, monkeypatch):
    captures = {
        "locs.csv": b'10,"A, ""B""."\r\n4,Existing.\n2,Old.\n2,New<br /> text.\n',
        "npcs.csv": b"1,\n2,Person.\n",
    }
    for filename, data in captures.items():
        (tmp_path / filename).write_bytes(data)
        monkeypatch.setitem(gaps.HASHES, filename, hashlib.sha256(data).hexdigest())
    audit = {
        "withoutGaps": True,
        "objects": {"missing": [{"id": 10}, {"id": 2}]},
        "npcs": {"missing": [{"id": 1}, {"id": 2}]},
    }
    expected = {
        "object-examine-gaps.json": r'{"2":"New text.","10":"A, \"B\"."}',
        "npc-examine-gaps.json": '{"2":"Person."}',
    }
    assert gaps.exports(tmp_path, audit) == expected
    assert gaps.exports(tmp_path, audit) == expected

    (tmp_path / "npcs.csv").write_bytes(b"2,Changed.")
    with pytest.raises(ValueError, match="npcs.csv"):
        gaps.exports(tmp_path, audit)


def test_rejects_audit_that_already_includes_gaps(tmp_path):
    with pytest.raises(ValueError, match="--without-gaps"):
        gaps.exports(tmp_path, {})
