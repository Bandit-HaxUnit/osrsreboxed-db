"""Fill a TSPS --without-gaps examine audit from Joshua-F/osrs-examines.

From a built TSPS checkout with its target cache, record uncovered IDs first.
    node server/scripts/audit-examines.mjs --without-gaps --out /tmp/examine-baseline.json

From this repository root, with the pinned CSV checkout alongside it, run
    python -m scripts.examines.gaps --source ../osrs-examines --audit /tmp/examine-baseline.json

Add --check to verify both docs/*-examine-gaps.json files without writing.
Keep the exports local pending permission to redistribute the capture.
"""

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path

REVISION = "771afcf0e0661d6f3ea72a5b5090e58099e73afd"
HASHES = {
    "locs.csv": "094ac2ca4540607dfbda39a8595433acc6ddacf4bd2e35c8f42f587e31910ddd",
    "npcs.csv": "dd6792c1f3a6f296ac9b8d3cfe35a4a146ac8f987b360c8ecad1bd0fc9ec3946",
}


def gap_text(capture, missing):
    ids = {row["id"] for row in missing}
    gaps = {}
    for raw_id, text in csv.reader(io.StringIO(capture)):
        identifier = int(raw_id)
        if identifier in ids:
            text = " ".join(re.sub(r"<br\s*/?>", " ", text, flags=re.I).split())
            if text:
                gaps[identifier] = text
    return json.dumps(gaps, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def exports(source, audit):
    if audit.get("withoutGaps") is not True:
        raise ValueError("Run the TSPS examine audit with --without-gaps")
    result = {}
    for kind, filename in (("object", "locs.csv"), ("npc", "npcs.csv")):
        data = (source / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != HASHES[filename]:
            raise ValueError(f"Expected {filename} from Joshua-F/osrs-examines@{REVISION}")
        missing = audit[kind + "s"]["missing"]
        result[f"{kind}-examine-gaps.json"] = gap_text(data.decode("utf-8"), missing)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    audit = json.loads(args.audit.read_bytes())
    for name, text in exports(args.source, audit).items():
        target = Path("docs") / name
        if args.check:
            if target.read_bytes() != text.encode("utf-8"):
                parser.error(f"{target} is stale, regenerate it")
        else:
            target.parent.mkdir(exist_ok=True)
            target.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
