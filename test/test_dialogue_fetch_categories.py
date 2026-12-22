"""Template categories must survive the API's clcontinue paging."""

from scripts.dialogues import fetch as collector


class Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def page(title, revid=None, categories=None):
    entry = {"title": title}
    if revid is not None:
        entry["revisions"] = [
            {"revid": revid, "slots": {"main": {"content": "{{Navbox}}"}}}
        ]
    if categories is not None:
        entry["categories"] = [{"title": name} for name in categories]
    return entry


class Session:
    """The API answers a two-title batch over two requests, as it does past the category limit."""

    def __init__(self):
        self.requests = []

    def get(self, url, headers=None, params=None, timeout=None):
        self.requests.append(dict(params))
        if "clcontinue" not in params:
            return Response(
                {
                    "continue": {"clcontinue": "2|Quest navboxes", "continue": "||"},
                    "query": {
                        "pages": [
                            page("Template:A", 11, ["Category:Navbox templates"]),
                            page("Template:B", 22),
                        ]
                    },
                }
            )
        return Response(
            {
                "batchcomplete": True,
                "query": {
                    "pages": [
                        page("Template:A"),
                        page(
                            "Template:B",
                            categories=[
                                "Category:Navbox templates",
                                "Category:Quest navboxes",
                            ],
                        ),
                    ]
                },
            }
        )


def test_categories_follow_clcontinue(monkeypatch, tmp_path):
    monkeypatch.setattr(collector.time, "sleep", lambda seconds: None)
    session = Session()
    pages = collector.download(
        ["Template:A", "Template:B"],
        tmp_path / "template-pages.json",
        session,
        with_categories=True,
    )

    assert [request.get("cllimit") for request in session.requests] == ["max", "max"]
    assert session.requests[1]["clcontinue"] == "2|Quest navboxes"
    assert pages["Template:A"] == {
        "revision": 11,
        "wikitext": "{{Navbox}}",
        "categories": ["Category:Navbox templates"],
    }
    assert pages["Template:B"] == {
        "revision": 22,
        "wikitext": "{{Navbox}}",
        "categories": ["Category:Navbox templates", "Category:Quest navboxes"],
    }
    assert collector.read_cache(tmp_path / "template-pages.json") == pages


def test_revision_only_downloads_send_no_category_paging(monkeypatch, tmp_path):
    monkeypatch.setattr(collector.time, "sleep", lambda seconds: None)

    class Single(Session):
        def get(self, url, headers=None, params=None, timeout=None):
            self.requests.append(dict(params))
            return Response({"query": {"pages": [page("Transcript:A", 5)]}})

    session = Single()
    pages = collector.download(["Transcript:A"], tmp_path / "pages.json", session)

    assert len(session.requests) == 1 and "cllimit" not in session.requests[0]
    assert pages == {"Transcript:A": {"revision": 5, "wikitext": "{{Navbox}}"}}
