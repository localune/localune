"""Public trend signals are leads. Only retrieved pages can support a script."""

import asyncio
import html
import json
import re
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

from app.db import utcnow
from app.http_fetch import fetch_public
from app.providers import ProviderError
from app.web_search import search

FEEDS = {
    "Search interest": "https://trends.google.com/trending/rss?geo=US",
    "World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Science": "https://www.sciencedaily.com/rss/top/science.xml",
    "Headlines": "https://www.theguardian.com/international/rss",
}


async def read(url, *, article=False):
    try:
        page = await fetch_public(url, article=True) if article else await fetch_public(url)
        if page.get("status") == 200 and page.get("text"):
            return page
    except (ValueError, ProviderError, OSError):
        pass
    return {}


def field(text, tag):
    found = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    if not found:
        return ""
    return " ".join(html.unescape(found[1].removeprefix("<![CDATA[").removesuffix("]]>")).split())


def headlines(text, today):
    # Excerpts may stop mid-item. Never expand XML entities or load external resources.
    for item in text.split("<item>")[1:13]:
        title, date = field(item, "title"), field(item, "pubDate")
        try:
            age = (today - parsedate_to_datetime(date).date()).days
        except (ValueError, OverflowError, TypeError):
            continue
        if title and -1 <= age <= 7:
            yield {"title": title[:180], "date": date[:40], "interest": field(item, "ht:approx_traffic")[:20]}


def pageviews(text):
    articles = text.partition('"articles":[')[2]
    for part in re.findall(r"\{[^{}]{1,600}\}", articles)[:42]:
        try:
            row = json.loads(part)
        except ValueError:
            continue
        title = row.get("article") if isinstance(row, dict) else None
        if (
            isinstance(title, str)
            and ":" not in title
            and title != "Main_Page"
            and type(row.get("views")) is int
        ):
            yield title.replace("_", " ")[:160], row["views"]


async def trends():
    today = utcnow().date()
    feeds = dict(FEEDS)
    for lag in (2, 9):
        date = today - timedelta(days=lag)
        feeds[date.isoformat()] = (
            f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia.org/all-access/{date:%Y/%m/%d}"
        )
    pages = await asyncio.gather(*(read(url) for url in feeds.values()))
    signals = []
    for label, page in zip(FEEDS, pages, strict=False):
        for row in headlines(page.get("text", ""), today):
            signals.append({"feed": label, "url": feeds[label], **row})
    last = dict(pageviews(pages[-1].get("text", "")))
    for title, views in pageviews(pages[-2].get("text", "")):
        day = (today - timedelta(days=2)).isoformat()
        signals.append(
            {
                "feed": "Wikipedia most read",
                "date": day,
                "title": title,
                "views": views,
                "week_earlier": last.get(title),
                "url": feeds[day],
            }
        )
    if not signals:
        raise ValueError("No current public signals. Check the station network before retrying.")
    return [dict(row, id=i) for i, row in enumerate(signals, 1)]


def domain(url):
    host = (urlsplit(url).hostname or "").removeprefix("www.")
    count = 3 if host.endswith((".co.uk", ".com.au", ".org.uk", ".gov.uk", ".co.jp")) else 2
    return ".".join(host.split(".")[-count:])


async def discover(query):
    try:
        return (await search(query))["sources"]
    except ProviderError:
        return []


def timed_program(text):
    """Keep other shows' scripts out of the evidence pool. Clocks alone also occur in primary records."""
    header = text[:650]
    if not re.search(
        r"(?i)\b(?:episode\s*[#:]?\s*\d+|podcast|runtime|running time|video transcript)\b", header
    ):
        return False
    markers = re.findall(r"(?<![\d:])(\d{1,2}):([0-5]\d)(?![\d:])", text[:7800])
    seconds = [int(m) * 60 + int(s) for m, s in markers]
    return any(
        s <= 10 and s < t < u < v for s, t, u, v in zip(seconds, seconds[1:], seconds[2:], seconds[3:])
    )


async def evidence(queries):
    results = await asyncio.gather(*(discover(query) for query in queries))
    candidates = {}
    for rank in range(5):
        for group in results:
            if len(group) > rank:
                src = group[rank]
                candidates.setdefault(src["url"], src["title"])
    pages, seen = [], set()
    for start in range(0, min(16, len(candidates)), 4):
        urls = list(candidates)[start : start + 4]
        batch = await asyncio.gather(*(read(url, article=True) for url in urls))
        for url, page in zip(urls, batch, strict=True):
            text = " ".join(page.get("text", "").split())
            if (
                len(text) < 700
                or not english_prose(text)
                or timed_program(text)
                or text[:320] in seen
                or "\x00" in text
            ):
                continue
            host = domain(page["url"])
            if not host or sum(p["publisher"] == host for p in pages) >= 2:
                continue
            seen.add(text[:320])
            pages.append(
                {
                    "id": len(pages) + 1,
                    "title": candidates[url],
                    "publisher": host,
                    "url": page["url"],
                    "text": text[:7800],
                    "article_links": page.get("links", []),
                }
            )
        if len(pages) >= 6 and len({p["publisher"] for p in pages}) >= 3:
            break
    return pages


def safe_queries(values):
    if not isinstance(values, list):
        return []
    return list(
        dict.fromkeys(
            q.strip()
            for q in values
            if isinstance(q, str) and re.fullmatch(r"[\w ,'’\-]{5,105}", q) and len(q.split()) >= 2
        )
    )[:4]


def windows(text, n=12):
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def resolve_signal(signals, lead):
    if not isinstance(lead, dict) or not isinstance(lead.get("headline"), str):
        return None

    def normalize(title):
        return re.findall(r"\w+", title.casefold())

    return next((row for row in signals if normalize(row["title"]) == normalize(lead["headline"])), None)


def combine(initial, deeper):
    pages = []
    seen = set()
    for page in [*initial[:1], *deeper, *initial[1:]]:
        publisher = page["publisher"]
        if publisher in seen or any(page["text"][:300] == p["text"][:300] for p in pages):
            continue
        pages.append({**page, "id": len(pages) + 1})
        seen.add(publisher)
        if len(pages) == 5:
            break
    return pages


def english_prose(text):
    # The series is narrated in English. Avoid reasoning over translated fragments
    # or letting navigation in English mask the language of the article.
    words = re.findall("[a-z]+", text.lower())
    common = set("the of and to in was on which their that this for from with are were".split())
    return (
        bool(words)
        and sum(w in common for w in words) / len(words) > 0.075
        and (len(words) < 120 or sum(w in common for w in words[:120]) >= 6)
    )


def anchors(line, pages, *, quantities=False):
    """Retrieve actual character ranges, never a quote or a URL supplied by the writer."""
    from collections import Counter
    from math import log

    from app.episode_quantities import NAMES

    def terms(s):
        words = re.findall("[a-z]+|[0-9]+", s.lower())
        found = {word for word in words if len(word) >= 4 and not word.isdigit()}
        if quantities:
            found.update("#" + str(NAMES.get(w, w)) for w in words if w in NAMES or w.isdigit())
        return found

    query = terms(line)
    amounts = {t for t in query if t.startswith("#")}
    fragments = []
    for page in pages:
        text = page["text"]
        for m in re.finditer(r"(?s).+?(?:[.!?]+(?=\s|$)|\Z)", text):
            if len(m[0]) < 25:
                continue
            start = m.start()
            for pos in range(start, m.end(), 380):
                end = min(m.end(), pos + 380)
                fragment = text[pos:end]
                fragments.append((terms(fragment), page["id"], pos, end, fragment))
    frequency = Counter(word for words, *_ in fragments for word in words)

    def score(fragment):
        # A contrast may turn on two small counts, even when one is spelled
        # differently. This is a retrieval hint only, never arithmetic proof.
        paired = len(amounts) >= 2 and amounts <= fragment[0]
        return paired, sum(log((len(fragments) + 1) / frequency[w]) for w in sorted(fragment[0] & query))

    ordered = sorted(fragments, key=score, reverse=True)
    return [
        {"page": page, "start": start, "end": end, "excerpt": snippet.strip()}
        for words, page, start, end, snippet in ordered[:3]
        if words & query
    ]


def focused_pages(pages, outline, index):
    """Allocate evidence by discriminative vocabulary, preserving original IDs.

    Prefer each sentence in just one chapter. When a brief is particularly
    sparse, allow the best matching background from a second publisher.
    """
    from collections import Counter
    from math import sqrt

    def terms(text):
        return {
            t
            for t in re.findall(r"[a-z]{4,}|\d{2,}(?:[.,]\d+)*", text.casefold())
            if t
            not in {
                "with",
                "that",
                "their",
                "were",
                "this",
                "when",
                "what",
                "from",
                "which",
                "into",
                "where",
                "they",
                "there",
                "have",
                "about",
                "also",
                "would",
                "than",
                "only",
                "other",
                "during",
                "first",
                "over",
                "been",
                "could",
                "more",
                "through",
                "because",
                "between",
                "after",
                "these",
                "while",
                "before",
                "some",
            }
        }

    vocabulary = [terms(brief) for brief in outline]
    counts = Counter(t for words in vocabulary for t in words)
    candidates = []
    for page in pages:
        sentences = re.split(r'(?<=[.!?])\s+(?=[“"A-Z0-9])', page["text"])
        ranked = []
        for pos, sentence in enumerate(sentences):
            if len(sentence) < 35 or len(sentence) > 1000:
                continue
            words = terms(sentence)
            weights = [
                sum(1 / counts[t] ** 2 for t in sorted(words & brief)) / sqrt(8 + len(brief))
                for brief in vocabulary
            ]
            score = weights[index]
            if score > 0:
                ranked.append((score == max(weights), score, pos, sentence))
        if ranked:
            candidates.append((page, sorted(ranked, reverse=True)))
    selected = []
    for page, ranked in candidates:
        matches = [row for row in ranked if row[0]][:14]
        if not matches and sum(rows[0][0] for _, rows in candidates) >= 2:
            continue
        rows = sorted(matches or ranked[:2], key=lambda row: row[2])
        selected.append({**page, "text": "\n".join(row[-1] for row in rows)})
    return selected if len(selected) >= 2 else pages


def public_terms(values, pages):
    """Only send words already in retrieved public evidence to search providers."""
    lexicon = set(re.findall(r"\w+", " ".join(p["text"] for p in pages).casefold()))
    result = []
    for query in safe_queries(values):
        terms = [t for t in re.findall(r"\w+", query) if t.casefold() in lexicon]
        if len(terms) >= 3:
            result.append(" ".join(terms))
    return list(dict.fromkeys(result))[:2]


async def chapter_sources(ask, angle, selected, pages):
    proposal = await ask(
        """Use only the public evidence for this chapter. Build two specific English searches of five to eight terms each, with distinctive proper names. Seek the original account of an event and the physical mechanism explaining it. Choose terms from the supplied excerpts. No dates unless directly relevant. Return {"queries":["words"]}.""",
        {"subject": angle, "excerpts": [p["text"][:1500] for p in selected]},
        400,
    )
    queries = public_terms(proposal.get("queries"), selected)
    if not queries:
        return []
    found = await evidence(queries)
    urls = {p["url"] for p in pages}
    known = {p["publisher"] for p in pages}
    vocabulary = {w for q in queries for w in q.lower().split() if len(w) >= 4}

    def rank(p):
        words = set(re.findall(r"\w+", p["text"].lower()))
        return len(vocabulary & words)

    candidates = sorted(found, key=lambda p: (p["publisher"] not in known, rank(p)), reverse=True)
    results = []
    for p in candidates:
        if p["url"] in urls or rank(p) < 3 or any(r["publisher"] == p["publisher"] for r in results):
            continue
        if any(p["text"][:300] == r["text"][:300] for r in pages):
            continue
        p.pop("article_links", None)
        results.append({**p, "id": max(row["id"] for row in pages) + len(results) + 1})
        if len(results) == 3:
            break
    return results


def short_sources(angle, pages):
    """Include new chapter reporting without copying an entire long film into the prompt."""
    ranked = []
    for page in pages:
        matches = anchors(angle, [page])
        words = set(re.findall(r"[a-z]{4,}", angle.casefold()))
        score = max(
            (len(words.intersection(re.findall(r"[a-z]{4,}", m["excerpt"].casefold()))) for m in matches),
            default=0,
        )
        row = {k: page[k] for k in ("id", "publisher", "title", "text")}
        if len(row["text"]) > 2600:
            row["text"] = row["text"][:1100] + "\n" + "\n".join(m["excerpt"] for m in matches)
        ranked.append((score, row))
    # Keep one page per publisher first. Document IDs must stay stable for the evidence check.
    first, rest = {}, []
    for _, row in sorted(ranked, key=lambda pair: pair[0], reverse=True):
        if row["publisher"] in first:
            rest.append(row)
        else:
            first[row["publisher"]] = row
    return [*first.values(), *rest][:7]


def relevant(topic, pages):
    """Reject same-name search noise before spending the independent-domain quota."""
    tokens = set(re.findall(r"[^\W_]+", topic.casefold()))
    numbers = {t for t in tokens if t.isdigit()}

    def matches(page):
        text = (page["title"] + " " + page["text"]).casefold()
        for block in (text[i : i + 200] for i in range(0, len(text), 100)):
            found = set(re.findall(r"[^\W_]+", block))
            if numbers <= found and len(found & tokens) >= max(1, (len(tokens) * 2 + 2) // 3):
                return True
        return False

    return [p for p in pages if matches(p)]


async def follow_records(topic, pages):
    """Prefer a publisher's detailed article to a short navigation/overview page.

    One hop. Never count another link from the same publication as independent.
    Use article URLs from the existing same-host parser, not model suggestions.
    """
    terms = set(re.findall(r"[^\W_]+", topic.casefold()))
    terms = {w for w in terms if len(w) >= 4 or w.isdigit()}
    plan = {}
    for i, p in enumerate(pages):
        links = p.pop("article_links", [])
        if len(p["text"]) >= 5000:
            continue
        for link in links:
            url = urlsplit(link)
            if (
                not terms
                or url.query
                or url.fragment
                or link == p["url"]
                or url.hostname != urlsplit(p["url"]).hostname
            ):
                continue
            slug = set(re.findall(r"[^\W_]+", url.path.lower()))
            if not terms <= slug or len(slug - terms) < 1 or any(w.isdigit() for w in slug - terms):
                continue
            plan.setdefault(i, []).append(link)
    choices = [(i, links[j]) for j in range(2) for i, links in plan.items() if j < len(links)][:6]
    found = await asyncio.gather(*(read(url, article=True) for i, url in choices))

    def score(text):
        # Prefer dense prose with attributable detail over biographies and lists of links.
        words = re.findall(r"[^\W_]+", text.casefold())
        sentences = sum(1 for s in re.split(r"(?<=[.!?])\s+", text) if 9 <= len(s.split()) <= 55)
        return min(50, sentences) + sum(min(8, words.count(t)) for t in terms)

    for (i, _), page in zip(choices, found, strict=True):
        text = " ".join(page.get("text", "").split())[:7800]
        if len(text) < 900 or not english_prose(text) or timed_program(text) or "\x00" in text:
            continue
        parent = pages[i]
        if domain(page["url"]) != parent["publisher"] or score(text) <= score(parent["text"]):
            continue
        candidate = {**parent, "title": text[:100], "text": text, "url": page["url"]}
        if relevant(topic, [candidate]) and not any(text[:300] == p["text"][:300] for p in pages):
            pages[i] = candidate
    return pages


def counterpoints(beats, pages, core):
    """Bring context from outside each line's chosen citations into the accuracy pass."""
    results = []
    used = set()
    for i, b in enumerate(beats):
        other = [p for p in pages if p["id"] not in b.sources]
        matches = anchors(b.line, other)
        for hit in sorted(matches, key=lambda h: h["page"] not in core):
            key = (hit["page"], hit["start"])
            if key in used:
                continue
            text = next(p["text"] for p in other if p["id"] == hit["page"])
            results.append(
                dict(index=i, page=hit["page"], excerpt=text[max(0, hit["start"] - 90) : hit["end"] + 120])
            )
            used.add(key)
            break
    return results


async def shortlist(ask, topic, initial, deeper):
    """Select for documentary value before committing to one excerpt per publisher."""
    rows = []
    for p in [*initial, *deeper]:
        if any(old["url"] == p["url"] or old["text"][:300] == p["text"][:300] for old in rows):
            continue
        rows.append(dict(p, id=len(rows) + 1))
    if len({p["publisher"] for p in rows}) < 3:
        return []
    rows = await follow_records(topic, rows)
    cards = []
    for page in rows:
        text = page["text"]
        cards.append(
            {
                **{k: page[k] for k in ("id", "publisher", "title")},
                "passages": [text[:540], text[len(text) // 2 :][:610], text[-420:]],
            }
        )
    choice = await ask(
        """Screen research for a nonfiction documentary about public_subject. Rank the documents that actually contain reporting or first-hand evidence of this specific real subject. Prefer institutional first-hand accounts with detailed prose, chronological records, named expert reporting and documented analysis. Read the excerpts. Ignore navigation, adaptations, allegations, other events with similar names, fiction, merchandising, scraped content and documents containing only headings, metadata or a table of contents. A prestigious publisher alone is not sufficient. Return {"ranked":[3,1,7]} with ALL useful document IDs, strongest first. Use numeric IDs from the packet. No new facts.""",
        {"public_subject": topic, "documents": cards},
        550,
    )
    ids = choice.get("ranked")
    if not isinstance(ids, list):
        return []
    ordered = [rows[i - 1] for i in ids[:40] if type(i) is int and 1 <= i <= len(rows)]
    return combine(ordered, [])


async def screen_supplements(ask, headline, angle, pages):
    data = {
        "subject": headline,
        "chapter": angle,
        "reports": [
            {k: p[k] for k in ("id", "publisher", "title")} | {"excerpt": p["text"][:1450]} for p in pages
        ],
    }
    response = await ask(
        """Screen this additional material strictly. Select only credible direct evidence on the exact event of this chapter. Reject unrelated pages, forums, commercial promotions, adaptations, unsupported reconstructions, speculation and scraped or generic automated summaries. Choose none if uncertain. Return {"use":[3,4]} with only the IDs provided.""",
        data,
        220,
    )
    selected = response.get("use")
    if not isinstance(selected, list):
        return []
    return [p for p in pages if p["id"] in {i for i in selected if type(i) is int}]


def contextualize(evidence, pages, core, record):
    """Keep the original event sequence beside isolated sentence matches.

    Every page ID given to the narrator must be available to its citation validator.
    Keep bounded headroom for audio editing and the independent review.
    """
    by_id = {p["id"]: p for p in evidence}
    excerpts = {}
    for event in record:
        excerpts.setdefault(event["page"], []).append(event["excerpt"])
    selected = []
    for page in pages:
        key = page["id"]
        if key not in by_id and key not in excerpts and key not in core:
            continue
        text = by_id.get(key, {}).get("text", "")
        if key in core and len(text) < 2400:
            text = page["text"][:5700]
        elif not text:
            text = "\n".join(excerpts[key])
        selected.append(
            {
                **{k: page[k] for k in ("id", "publisher", "title")},
                "text": text[: 5700 if key in core else 2450],
            }
        )
    return selected


def institutional_queries(topic, initial, proposed):
    """Look up a named organization separately from broad search results."""
    from collections import Counter

    corpus = " ".join(p["text"] for p in initial)
    counts = Counter(re.findall(r"\b[A-Z]{3,8}\b", corpus))
    options = [w for w, n in counts.most_common(3) if n >= 3 and w.casefold() not in topic.casefold()]
    if (
        isinstance(proposed, str)
        and re.fullmatch(r"[a-zA-Z ]{2,32}", proposed)
        and proposed.casefold() in corpus.casefold()
    ):
        options.insert(0, proposed)
    return list(dict.fromkeys((topic + " " + name)[:105] for name in options))[:2]
