"""Holiday transcripts use the same revision/dependency/identity collection pipeline."""

import json

import pytest
import requests

from scripts.dialogues import fetch


@pytest.fixture
def wiki(monkeypatch, tmp_path):
    categories = {
        "NPC dialogue": ["Transcript:Existing NPC"],
        "Pet dialogue": ["Transcript:Existing NPC"],
        "Quest transcript": ["Transcript:Existing quest"],
        "Miniquest transcript": ["Transcript:Existing miniquest"],
        "Event transcript": ["Transcript:2025 Christmas event", "Transcript:Existing NPC"],
    }
    pages = {
        "Transcript:Existing NPC": "* '''Player:''' Hello.",
        "Transcript:Existing quest": "{{Transcript list|Player|Existing NPC}}",
        "Transcript:Existing miniquest": "* '''Player:''' A fixture miniquest.",
        "Transcript:2025 Christmas event": (
            "{{Transcript list|Player|Cook (Blue Moon Inn)}}\n"
            "[[Transcript:Holiday dependency]]\n* '''Player:''' A fixture meal."
        ),
        "Transcript:Holiday dependency": "* '''Player:''' A fixture reply.",
        "Existing NPC": "{{Infobox NPC|id=1|name=Existing NPC}}",
        "Cook (Blue Moon Inn)": "{{Infobox NPC|id=2895|name=Cook}}",
    }
    calls = []

    class Response:
        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data

        def raise_for_status(self):
            pass

    def get(session, url, *, params, **kwargs):
        calls.append(dict(params))
        if params.get("list") == "categorymembers":
            category = params["cmtitle"].removeprefix("Category:")
            return Response({"query": {"categorymembers": [
                {"title": name} for name in categories[category]
            ]}})
        return Response({"query": {"pages": [
            {"title": title, "revisions": [{"revid": 17, "slots": {
                "main": {"content": pages[title]}
            }}]} if title in pages else {"title": title, "missing": True}
            for title in params["titles"].split("|")
        ]}})

    monkeypatch.setattr(requests.Session, "get", get)
    monkeypatch.setattr(fetch.time, "sleep", lambda _: None)
    for key, file in [("CACHE", "npc.json"), ("QUEST_CACHE", "reference.json"),
                      ("NPC_CACHE", "identities.json")]:
        monkeypatch.setattr(fetch, key, tmp_path / file)
    return categories, calls


def test_event_transcripts_follow_real_collector_download_and_identity_paths(wiki):
    result = fetch.fetch()
    assert set(result) == {"Transcript:Existing NPC"}
    reference = fetch.read_cache(fetch.QUEST_CACHE)
    assert "Transcript:Existing miniquest" in reference
    assert reference["Transcript:2025 Christmas event"]["revision"] == 17
    assert "Transcript:Holiday dependency" in reference
    assert "Transcript:Existing NPC" not in reference
    assert "Cook (Blue Moon Inn)" in fetch.read_cache(fetch.NPC_CACHE)
    assert json.loads(fetch.CACHE.read_text()) == result


def test_refresh_fetches_event_roots_once_and_keeps_dependencies(wiki):
    _, calls = wiki
    fetch.fetch()
    calls.clear()
    fetch.fetch(refresh=True)
    title_batches = [call["titles"].split("|") for call in calls if "titles" in call]
    assert sum("Transcript:2025 Christmas event" in batch for batch in title_batches) == 1
    assert sum("Transcript:Holiday dependency" in batch for batch in title_batches) == 1
    assert "Transcript:Holiday dependency" in fetch.read_cache(fetch.QUEST_CACHE)


def test_empty_event_category_fails_before_publishing_source_caches(wiki):
    categories, _ = wiki
    categories["Event transcript"] = []
    with pytest.raises(ValueError, match="Event transcript returned no transcripts"):
        fetch.fetch()
    assert not fetch.CACHE.exists()
    assert not fetch.QUEST_CACHE.exists()


def _seed(path, titles):
    fetch.save(
        path,
        {
            title: {"revision": 1, "wikitext": "* '''Player:''' Old."}
            for title in titles
        },
    )


def test_full_fetch_prunes_transcripts_that_left_the_categories(wiki):
    # A cache from before the Wiki renamed or removed some transcripts.
    _seed(fetch.CACHE, ["Transcript:Existing NPC", "Transcript:Renamed tutor"])
    _seed(fetch.QUEST_CACHE, ["Transcript:Existing quest", "Transcript:Retired quest"])
    result = fetch.fetch()
    assert set(result) == {"Transcript:Existing NPC"}
    assert set(fetch.read_cache(fetch.CACHE)) == {"Transcript:Existing NPC"}
    reference = fetch.read_cache(fetch.QUEST_CACHE)
    assert "Transcript:Retired quest" not in reference
    assert "Transcript:Renamed tutor" not in reference
    # Listed roots and what they link stay.
    assert {
        "Transcript:Existing quest",
        "Transcript:2025 Christmas event",
        "Transcript:Holiday dependency",
    } <= set(reference)


def test_a_delisted_npc_transcript_that_is_still_linked_becomes_a_reference_page(wiki):
    categories, _ = wiki
    categories["NPC dialogue"] = [
        "Transcript:Existing NPC",
        "Transcript:Holiday dependency",
    ]
    fetch.fetch()
    assert "Transcript:Holiday dependency" in fetch.read_cache(fetch.CACHE)
    categories["NPC dialogue"] = ["Transcript:Existing NPC"]
    fetch.fetch()
    assert "Transcript:Holiday dependency" not in fetch.read_cache(fetch.CACHE)
    assert (
        fetch.read_cache(fetch.QUEST_CACHE)["Transcript:Holiday dependency"]["revision"]
        == 17
    )


def test_targeted_download_refreshes_named_titles_without_pruning(wiki):
    _seed(fetch.CACHE, ["Transcript:Existing NPC", "Transcript:Renamed tutor"])
    session = requests.Session()
    fetch.download(["Transcript:Existing NPC"], fetch.CACHE, session, refresh=True)
    cached = fetch.read_cache(fetch.CACHE)
    assert cached["Transcript:Existing NPC"]["revision"] == 17
    assert "Transcript:Renamed tutor" in cached
