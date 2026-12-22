"""Cache NPC, quest and event transcripts, their references, and NPC identity pages."""

import json
import time

import mwparserfromhell as mw

import config
from scripts.wiki.wiki_page_text import WikiPageText
from scripts.wiki.wiki_page_titles import WikiPageTitles

API = "https://oldschool.runescape.wiki/api.php"
DIALOGUE_CATEGORIES = (
    "NPC dialogue",
    "Pet dialogue",
    "Quest transcript",
    "Miniquest transcript",
    "Event transcript",
)
TRANSCRIPT_CATEGORIES = ("Quest transcript", "Miniquest transcript", "Event transcript")
# Item transcripts are not collected by category (most describe quest notes that a
# quest transcript already links). These are the item options a game plays from data:
# holiday reward items whose conversation has no NPC to start it.
ITEM_TRANSCRIPTS = (
    "Transcript:Haunted wine bottle",
    "Transcript:Magic egg ball",
    "Transcript:Secret santa present",
)
CACHE = config.DATA_PATH / "dialogues" / "wiki-pages.json"
QUEST_CACHE = CACHE.with_name("quest-pages.json")
NPC_CACHE = CACHE.with_name("npc-pages.json")
TEMPLATE_CACHE = CACHE.with_name("template-pages.json")
# Where the wiki redirects a dialogue's shop link that names no shop page: a shop
# page moved ("Armour Shop (Jatizso)" is "Armour Shop" since revision 242) while
# the transcripts still link its old title.
SHOP_REDIRECT_CACHE = CACHE.with_name("shop-redirects.json")


def save(path, data, *, minified=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    text = json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
        **({"separators": (",", ":")} if minified else {"indent": 2}),
    )
    temporary.write_text(text if minified else text + "\n", encoding="utf-8")
    temporary.replace(path)


def read_cache(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def transcript_type(raw):
    """Classify only an unambiguous top-level Transcript declaration."""
    kinds = set()
    for template in mw.parse(raw).filter_templates(recursive=False):
        if str(template.name).strip().casefold() != "transcript":
            continue
        key = "type" if template.has("type") else 1
        value = str(template.get(key).value) if template.has(key) else ""
        kinds.add(" ".join(value.split()).casefold())
    return next(iter(kinds)) if len(kinds) == 1 and "" not in kinds else "unclassified"


def _identity_title(value):
    code = mw.parse(str(value).strip())
    links = code.filter_wikilinks(recursive=False)
    if links:
        if len(links) != 1 or str(code).strip() != str(links[0]):
            raise ValueError("Ambiguous transcript identity link")
        value = str(links[0].title)
    title = " ".join(str(value).replace("_", " ").split("#", 1)[0].split())
    if not title or any(mark in title for mark in ("{{", "}}", "[[", "]]", "|")):
        raise ValueError("Invalid transcript identity link")
    return title[:1].upper() + title[1:]


def transcript_identity(raw, name, npc_pages=None):
    """Use original article links, never a display-name similarity guess."""
    declarations = [
        template
        for template in mw.parse(raw).filter_templates(recursive=False)
        if str(template.name).strip().casefold() == "transcript"
    ]
    targets = {
        _identity_title(template.get("link").value)
        for template in declarations
        if template.has("link")
    }
    if len(targets) > 1:
        raise ValueError(f"Ambiguous transcript identity: {name}")
    target = next(iter(targets), name)
    if any(template.has("link") for template in declarations):
        return target
    if transcript_type(raw) != "pet" or not npc_pages:
        return target
    # Some Pet transcripts omit link= while their title article describes the
    # monster. Follow only its explicit disambiguation labelled "the pet".
    alternatives = set()
    article = npc_pages.get(target, {}).get("wikitext", "")
    for template in mw.parse(article).filter_templates(recursive=False):
        if (
            str(template.name).strip().casefold() == "otheruses"
            and template.has(2)
            and template.has(3)
            and " ".join(str(template.get(2).value).split()).casefold() == "the pet"
        ):
            alternatives.add(_identity_title(template.get(3).value))
    if len(alternatives) > 1:
        raise ValueError(f"Ambiguous transcript identity: {name}")
    return next(iter(alternatives), target)


def trailing_template_name(raw, name):
    """Return a standalone, non-bulleted final template named after the page."""
    lines = [line.strip() for line in str(raw).splitlines() if line.strip()]
    if not lines or lines[-1].startswith("*"):
        return None
    line = lines[-1]
    code = mw.parse(line)
    templates = code.filter_templates(recursive=False)
    if (
        len(templates) != 1
        or str(templates[0]).strip() != line
        or templates[0].params
        or str(templates[0].name).strip().casefold() != name.casefold()
    ):
        return None
    return str(templates[0].name).strip()


def navigation_template(page):
    """Classify a template as navigation from its fetched source or categories."""
    categories = {str(value).casefold() for value in page.get("categories", [])}
    if any("navbox" in category for category in categories):
        return True
    templates = mw.parse(str(page.get("wikitext", ""))).filter_templates(
        recursive=False
    )
    return bool(
        templates and str(templates[0].name).strip().casefold().startswith("navbox")
    )


def load_navigation_templates():
    if not TEMPLATE_CACHE.exists():
        raise FileNotFoundError(f"Missing dialogue template cache: {TEMPLATE_CACHE}")
    return {
        title.removeprefix("Template:")
        for title, page in read_cache(TEMPLATE_CACHE).items()
        if navigation_template(page)
    }


def transcript_targets(raw):
    return {
        str(link.title).split("#", 1)[0].strip().replace("_", " ")
        for link in mw.parse(raw).filter_wikilinks()
        if str(link.title).strip().startswith("Transcript:")
    }


def participant_pages(raw):
    pages = set()
    for template in mw.parse(raw).filter_templates():
        if str(template.name).strip().casefold() != "transcript list":
            continue
        for param in template.params:
            if not str(param.name).strip().isdigit():
                continue
            value = str(param.value).strip()
            links = mw.parse(value).filter_wikilinks()
            page = (
                str(links[0].title)
                if links
                else value.replace("{{!}}", "|").split("|", 1)[0]
            )
            if page.casefold() not in ("player", "noplayer", ""):
                pages.add(page.strip())
    return sorted(pages)


def fetch_redirects(titles, session):
    """Ask the wiki where each title redirects; titles that aren't redirects are left out.

    :param titles: Page titles as a transcript links them.
    :param session: A requests session for the wiki API.
    :return: ``{title: final redirect target}``, sorted by title.
    """
    titles = sorted(set(titles))
    redirects = {}
    for offset in range(0, len(titles), 50):
        batch = titles[offset : offset + 50]
        response = session.get(
            API,
            headers=config.custom_agent,
            params={
                "action": "query",
                "format": "json",
                "formatversion": 2,
                "redirects": 1,
                "titles": "|".join(batch),
            },
            timeout=60,
        )
        response.raise_for_status()
        result = response.json()
        if "error" in result:
            raise ValueError(result["error"])
        query = result.get("query", {})
        normalized = {n["from"]: n["to"] for n in query.get("normalized", [])}
        moved = {r["from"]: r["to"] for r in query.get("redirects", [])}
        for title in batch:
            target, seen = normalized.get(title, title), set()
            while target in moved and target not in seen:
                seen.add(target)
                target = moved[target]
            if seen:
                redirects[title] = target
        time.sleep(1)
    return dict(sorted(redirects.items()))


def download(names, path, session, refresh=False, with_categories=False):
    pages = read_cache(path)
    missing = sorted(set(names) if refresh else set(names) - pages.keys())
    for offset in range(0, len(missing), 50):
        batch = missing[offset : offset + 50]
        params = {
            "action": "query",
            "format": "json",
            "formatversion": 2,
            "prop": "revisions|categories" if with_categories else "revisions",
            "rvprop": "ids|content",
            "rvslots": "main",
            "redirects": 1,
            "titles": "|".join(batch),
        }
        if with_categories:
            # Without cllimit the API returns only 10 categories for the whole batch
            # and the rest behind clcontinue; follow it so every page keeps its list.
            params["cllimit"] = "max"
        fetched, aliases, continuation = {}, {}, {}
        while True:
            response = session.get(
                API,
                headers=config.custom_agent,
                params={**params, **continuation},
                timeout=60,
            )
            response.raise_for_status()
            result = response.json()
            if "error" in result:
                raise ValueError(result["error"])
            query = result["query"]
            for page in query["pages"]:
                if "missing" in page or "invalid" in page:
                    fetched[page["title"]] = {"missing": True}
                    continue
                entry = fetched.setdefault(page["title"], {})
                if page.get("revisions"):
                    revision = page["revisions"][0]
                    entry["revision"] = revision["revid"]
                    entry["wikitext"] = revision["slots"]["main"]["content"]
                if with_categories:
                    entry.setdefault("categories", []).extend(
                        category["title"] for category in page.get("categories", [])
                    )
            aliases.update(
                (item["from"], item["to"])
                for kind in ("normalized", "redirects")
                for item in query.get(kind, [])
            )
            continuation = result.get("continue")
            if not continuation:
                break
        incomplete = [
            title
            for title, page in fetched.items()
            if not page.get("missing") and "wikitext" not in page
        ]
        if incomplete:
            raise ValueError(f"No revision returned: {incomplete[0]}")
        for title in batch:
            target, seen = title, set()
            while target in aliases and target not in seen:
                seen.add(target)
                target = aliases[target]
            if target not in fetched:
                raise ValueError(f"Incomplete batch: {title}")
            pages[title] = dict(
                fetched[target], **({"title": target} if target != title else {})
            )
        save(path, pages)
        print(
            f"{path.name}: downloaded {min(offset + 50, len(missing))}/{len(missing)}",
            flush=True,
        )
        time.sleep(0.3)
    return pages


def prune(path, pages, keep, what):
    """Drop cached pages a full fetch no longer reaches, as the shop page cache does.

    download() only adds or refreshes titles, so a transcript the Wiki renamed or took out
    of its category would stay cached and keep being exported. The category listing (and,
    for reference pages, what the listed transcripts link) is authoritative. Targeted
    downloads of named titles never call this.
    """
    kept = {title: page for title, page in pages.items() if title in keep}
    if len(kept) != len(pages):
        print(
            f"{path.name}: dropping {len(pages) - len(kept)} cached pages no longer {what}",
            flush=True,
        )
        save(path, kept)
    return kept


def referenced(npc_pages, quests, roots, npc_names):
    """The reference pages a full fetch keeps: the listed roots and every page they or the NPC transcripts link."""
    keep = set(roots)
    frontier = [
        *npc_pages.values(),
        *(quests[title] for title in roots if title in quests),
    ]
    while frontier:
        page = frontier.pop()
        for target in transcript_targets(page.get("wikitext", "")):
            if target in npc_names or target in keep:
                continue
            keep.add(target)
            if target in quests:
                frontier.append(quests[target])
    return keep


def fetch(refresh=False):
    categories = {}
    for category in DIALOGUE_CATEGORIES:
        titles = WikiPageTitles(API, [category])
        titles.extract_page_titles()
        categories[category] = {
            title for title in titles if title.startswith("Transcript:")
        }
        if not categories[category]:
            raise ValueError(f"{category} returned no transcripts")
    session = WikiPageText(API, "").session
    npc_names = categories["NPC dialogue"] | categories["Pet dialogue"]
    transcript_names = set().union(
        *(categories[category] for category in TRANSCRIPT_CATEGORIES),
        ITEM_TRANSCRIPTS,
    )
    pages = download(npc_names, CACHE, session, refresh)
    # Pruned before the links are followed, so a transcript that left the NPC
    # categories but is still linked is fetched again as a reference page.
    pages = prune(CACHE, pages, npc_names, "in the NPC or pet dialogue categories")
    roots = transcript_names - npc_names
    quests = download(roots, QUEST_CACHE, session, refresh)
    # A page previously reached only through a transcript link can later be
    # listed as an NPC/pet. Its authoritative copy now lives in the NPC cache;
    # keeping the old reference copy would make the exporter reject both groups.
    # Pages nothing listed links any more go too, before a refresh spends calls on them.
    quests = prune(
        QUEST_CACHE,
        quests,
        referenced(pages, quests, roots, npc_names),
        "listed or linked",
    )
    if refresh:
        quests = download(set(quests) - transcript_names, QUEST_CACHE, session, True)
    # Follow explicit dependencies to a fixed point. Cache missing pages too, so a
    # broken wiki link is reported once rather than retried forever.
    while True:
        targets = set().union(
            *(
                transcript_targets(p.get("wikitext", ""))
                for p in [*pages.values(), *quests.values()]
            )
        )
        missing = targets - pages.keys() - quests.keys()
        if not missing:
            break
        quests = download(missing, QUEST_CACHE, session)
    # A refreshed revision can drop a link; what it alone reached goes as well.
    quests = prune(
        QUEST_CACHE,
        quests,
        referenced(pages, quests, roots, npc_names),
        "listed or linked",
    )
    footer_templates = set()
    for title, page in [*pages.items(), *quests.items()]:
        template = trailing_template_name(
            page.get("wikitext", ""), title.removeprefix("Transcript:")
        )
        if template:
            footer_templates.add("Template:" + template)
    download(
        footer_templates,
        TEMPLATE_CACHE,
        session,
        refresh,
        with_categories=True,
    )
    identity_names = {
        transcript_identity(
            pages[title].get("wikitext", ""), title.removeprefix("Transcript:")
        )
        for title in npc_names
    }
    for page in quests.values():
        identity_names.update(participant_pages(page.get("wikitext", "")))
    identities = download(identity_names, NPC_CACHE, session, refresh)
    linked_names = {
        transcript_identity(
            pages[title].get("wikitext", ""),
            title.removeprefix("Transcript:"),
            identities,
        )
        for title in npc_names
    }
    additional_names = linked_names - identity_names
    if additional_names and (refresh or additional_names - identities.keys()):
        download(additional_names, NPC_CACHE, session, refresh)
    save(CACHE, {name: pages[name] for name in sorted(npc_names)})
    return {name: pages[name] for name in sorted(npc_names)}


if __name__ == "__main__":
    fetch()
