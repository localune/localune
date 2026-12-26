"""Discover public institutional films. No free-form archive URLs or general uploads."""

import json
import re
from urllib.parse import urlencode

from app.episode_catalog import MIB, Candidate, allowed, plain

COLLECTIONS = ("johnsonspacecentervideocollection", "jsc-pao-video-collection", "gov.archives.arc")
KEY = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{1,149}"
SKIP = re.compile(
    r"copyright|©|all rights reserved|courtesy|third.party|licensed|creative commons|interview|press conference|news conference|podcast|media briefing|trailer|livestream|music video",
    re.I,
)


def name(raw):
    title = re.sub(r"\.(wmv|mov|mp4|mxf|avi)$", "", plain(raw, 160), flags=re.I)
    return " ".join(title.replace("_", " ").replace("-", " ").split())[:120]


def reel(data, key):
    meta = data["metadata"]
    if (
        meta["identifier"] != key
        or not re.fullmatch(KEY, key)
        or meta["mediatype"] != "movies"
        or meta.get("access-restricted-item")
        or meta.get("licenseurl")
        or not isinstance(meta["collection"], list)
        or not re.fullmatch(r"/[0-9]{1,3}/items/" + re.escape(key), data["dir"])
    ):
        return None
    groups = set(meta["collection"])
    creator = str(meta.get("creator", "")).casefold()
    if (
        "nasa" in groups
        and groups.intersection(COLLECTIONS[:2])
        and (creator in {"nasa", "nasa/jsc"} or re.fullmatch(r"[a-z0-9._-]+@nasa\.gov", creator))
    ):
        credit = "NASA"
        terms = "https://www.nasa.gov/nasa-brand-center/images-and-media/"
    elif (
        COLLECTIONS[2] in groups
        and creator in {"national archives and records administration", "us national archives"}
        and str(meta.get("rights", "")).strip().casefold() in {"public domain", "public domain."}
    ):
        credit = "NARA"
        terms = "https://www.archives.gov/research/motion-pictures/permissions"
    else:
        return None
    title = name(meta["title"])
    text = plain(meta.get("description"), 1800)
    if not title or SKIP.search(title + " " + text + " " + str(meta.get("rights", ""))):
        return None
    files = []
    for row in data["files"][:160]:
        filename = row.get("name", "")
        if not re.fullmatch(KEY + r"\.mp4", filename) or row.get("private"):
            continue
        w, h = int(row.get("width") or 0), int(row.get("height") or 0)
        if not (
            360 <= min(w, h)
            and 600 <= max(w, h) <= 2048
            and w * h <= 2200000
            and 0 < int(row["size"]) <= 8192 * MIB
        ):
            continue
        urls = tuple(
            dict.fromkeys(
                url
                for mirror in ("d1", "d2")
                if allowed(url := "https://" + data.get(mirror, "") + data["dir"] + "/" + filename)
                and url.split("/")[2] == data.get(mirror)
            )
        )
        if urls:
            files.append((min(1280, w), urls))
    if files:
        return Candidate(
            credit,
            title,
            text[:540],
            "https://archive.org/details/" + key,
            credit,
            terms,
            True,
            max(files)[1],
        )


async def find_reels(budget, subject):
    if not re.fullmatch(r"[\w ]{3,80}", subject):
        return []
    query = (
        'title:("'
        + subject
        + '") AND mediatype:movies AND ('
        + " OR ".join("collection:" + k for k in COLLECTIONS)
        + ")"
    )
    params = urlencode({"q": query, "fl[]": "identifier,title", "rows": 36, "output": "json"})
    errors = (ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError, OverflowError)
    try:
        index = await budget.get("https://archive.org/advancedsearch.php?" + params, catalog=True)
        rows = json.loads(index)["response"]["docs"][:36]
        keys = list(
            dict.fromkeys(
                r["identifier"]
                for r in rows
                if re.fullmatch(KEY, r["identifier"]) and not SKIP.search(name(r["title"]))
            )
        )
    except errors:
        return []
    result = []
    for key in keys[:10]:
        if budget.requests < 50:
            break
        try:
            body = await budget.get("https://archive.org/metadata/" + key, catalog=True)
            record = reel(json.loads(body), key)
            if record:
                result.append(record)
        except errors:
            continue
    return result
