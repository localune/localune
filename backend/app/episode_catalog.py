"""Fixed anonymous catalogs. No URLs, filenames or network calls supplied by the editor."""

import asyncio
import html
import json
import re
from dataclasses import dataclass
from urllib.parse import quote, urlencode, urlsplit

import httpx

from app.http_fetch import pinned_request, public_addresses

MIB = 1024**2
API = {
    "images-api.nasa.gov": "/search",
    "commons.wikimedia.org": "/w/api.php",
    "api.openverse.org": "/v1/images/",
}
MEDIA = {
    "images-assets.nasa.gov": r"/(?:image|video)/[a-zA-Z0-9._-]+/[a-zA-Z0-9._~-]+\.(?:jpg|mp4)",
    "live.staticflickr.com": r"/[0-9]+/[a-zA-Z0-9_-]+\.jpg",
    "upload.wikimedia.org": r"/wikipedia/commons/[a-f0-9]/[a-f0-9]{2}/[^/\\?#]+\.(?:webm|jpg|jpeg)",
}
AGENT = "Localune/0.15 (https://localune.dev; business@localune.dev)"


def allowed(url, catalog=False):
    if (
        not isinstance(url, str)
        or not url.isascii()
        or len(url) > 1800
        or re.search(r"[\s\\\x00-\x1f#]", url)
    ):
        return False
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    if p.scheme != "https" or not p.netloc or p.netloc != p.hostname:
        return False
    if catalog:
        if p.netloc == "archive.org":
            return (p.path == "/advancedsearch.php" and bool(p.query)) or (
                not p.query and bool(re.fullmatch(r"/metadata/[a-zA-Z0-9][a-zA-Z0-9_.-]{1,149}", p.path))
            )
        return API.get(p.netloc) == p.path and bool(p.query)
    if re.fullmatch(r"(?:dn|ia)[0-9]{5,8}\.us\.archive\.org", p.netloc):
        return not p.query and bool(
            re.fullmatch(
                r"/[0-9]{1,3}/items/[a-zA-Z0-9][a-zA-Z0-9_.-]{1,149}/[a-zA-Z0-9][a-zA-Z0-9_.-]{1,149}\.mp4",
                p.path,
            )
        )
    return (
        not p.query
        and p.netloc in MEDIA
        and not {".", ".."}.intersection(p.path.split("/"))
        and not re.search(r"%2f|%5c|%2e|%00", p.path, re.I)
        and bool(re.fullmatch(MEDIA[p.netloc], p.path, re.I))
    )


@dataclass
class Budget:
    remaining: int = 480 * MIB
    requests: int = 110

    async def get(self, url, *, catalog=False, span=None, headers_out=None):
        extra = {}
        if span is not None:
            start, end = span
            if (
                catalog
                or not url.endswith(".mp4")
                or not 0 <= start <= end < 8 * 1024 * MIB
                or end - start >= 32 * MIB
            ):
                return b""
            extra = {"Range": f"bytes={start}-{end}"}
        if not allowed(url, catalog) or self.requests <= 0 or self.remaining < 1024:
            return b""
        self.requests -= 1
        limit = min(
            self.remaining, (1 if catalog else 64 if url.lower().endswith((".mp4", ".webm")) else 10) * MIB
        )
        try:
            async with asyncio.timeout(12 if catalog else 45):
                host = urlsplit(url).hostname
                addresses = await public_addresses(host)
                for address in sorted(addresses, key=lambda a: ":" in a)[:2]:
                    pinned, auth, ext = pinned_request(url, address)
                    try:
                        async with httpx.AsyncClient(
                            trust_env=False, follow_redirects=False, timeout=10
                        ) as client:
                            async with client.stream(
                                "GET",
                                pinned,
                                headers={**auth, "User-Agent": AGENT, "Accept-Encoding": "identity", **extra},
                                extensions=ext,
                            ) as response:
                                size = int(response.headers.get("content-length", "0"))
                                if (
                                    response.status_code != (206 if span else 200)
                                    or not 0 <= size <= limit
                                    or response.headers.get("content-encoding", "identity") != "identity"
                                ):
                                    return b""
                                if span:
                                    match = re.fullmatch(
                                        r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("content-range", "")
                                    )
                                    if not match:
                                        return b""
                                    first, last, total = map(int, match.groups())
                                    if (
                                        first != start
                                        or last != min(total - 1, end)
                                        or not 0 < size == last - first + 1
                                        or total > 8192 * MIB
                                    ):
                                        return b""
                                    if headers_out is not None:
                                        headers_out.update(total=total, etag=response.headers.get("etag"))
                                data = bytearray()
                                async for chunk in response.aiter_raw(65536):
                                    self.remaining -= len(chunk)
                                    if self.remaining < 0 or len(data) + len(chunk) > limit:
                                        return b""
                                    data.extend(chunk)
                                return bytes(data) if not size or len(data) == size else b""
                    except (httpx.ConnectError, httpx.ConnectTimeout):
                        continue
        except (ValueError, OSError, httpx.HTTPError):
            pass
        return b""


@dataclass(frozen=True)
class Candidate:
    provider: str
    title: str
    description: str
    page: str
    creator: str
    rights: str
    video: bool
    urls: tuple[str, ...]


def plain(text, limit=120):
    return " ".join(re.sub("<[^>]*>", " ", html.unescape(str(text or "")[:2048])).split())[:limit]


def nasa(data):
    for item in data["collection"]["items"][:90]:
        row = item["data"][0]
        key = row["nasa_id"]
        medium = row["media_type"]
        if medium not in ("video", "image") or not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9._-]{1,149}", key):
            continue
        desc = plain(row.get("description"), 1800)
        title = plain(row.get("title"))
        author = plain(row.get("photographer"))
        if author and "nasa" not in author.lower():
            continue
        if not title or re.search(
            r"copyright|©|all rights reserved|courtesy|third.party|licensed|creative commons|interview|press conference|news conference|podcast|media briefing|talks about|explains how|trailer|livestream",
            title + " " + desc,
            re.I,
        ):
            continue
        video = medium == "video"
        variants = (
            ("medium.mp4", "orig.mp4", "large.mp4", "small.mp4")
            if video
            else ("large.jpg", "medium.jpg", "orig.jpg")
        )
        yield Candidate(
            "NASA",
            title,
            desc[:540],
            "https://images.nasa.gov/details/" + key,
            author or "NASA " + plain(row.get("center"), 12),
            "https://www.nasa.gov/nasa-brand-center/images-and-media/",
            video,
            tuple(f"https://images-assets.nasa.gov/{medium}/{key}/{key}~{v}" for v in variants),
        )


def openverse(data):
    for row in data["results"][:12]:
        if row.get("license") not in ("cc0", "pdm") or row.get("mature") is not False:
            continue
        url = row["url"]
        if not allowed(url) or not url.lower().endswith((".jpg", ".jpeg")):
            continue
        page = row["foreign_landing_url"]
        if not re.fullmatch(
            r"https://(?:www\.flickr\.com/photos/|commons\.wikimedia\.org/wiki/File:)[^\s?#\\]{1,600}", page
        ):
            continue
        tags = " ".join(
            plain(t["name"], 40)
            for t in (row.get("tags") or [])[:12]
            if isinstance(t, dict) and t.get("name")
        )
        yield Candidate(
            "Openverse",
            plain(row.get("title")),
            tags[:165],
            page,
            plain(row.get("creator")),
            row["license"].upper(),
            False,
            (url,),
        )


def commons(data):
    for row in list(data["query"]["pages"].values())[:12]:
        info = row["imageinfo"][0]
        url = info["url"]
        video = url.lower().endswith(".webm")
        if not allowed(url) or not 0 < info["size"] <= (64 if video else 10) * MIB:
            continue
        meta = info["extmetadata"]

        def field(name):
            return plain(meta.get(name, {}).get("value"), 200)

        rights = field("LicenseShortName")
        if rights not in ("Public domain", "CC0", "CC0 1.0"):
            continue
        title = row["title"].removeprefix("File:")
        yield Candidate(
            "Wikimedia Commons",
            plain(title),
            field("ImageDescription"),
            "https://commons.wikimedia.org/wiki/File:" + quote(title.replace(" ", "_"), safe=""),
            field("Artist"),
            rights,
            video,
            (url,),
        )


async def lookup(budget, provider, query, *, page=1):
    host, values, parse = {
        "nasa": ("images-api.nasa.gov", dict(q=query, media_type="video", page_size=90), nasa),
        "stills": ("images-api.nasa.gov", dict(q=query, media_type="image", page_size=90), nasa),
        "openverse": (
            "api.openverse.org",
            dict(q=query, license="cc0,pdm", page_size=12, mature="false"),
            openverse,
        ),
        "commons": (
            "commons.wikimedia.org",
            dict(
                action="query",
                generator="search",
                gsrnamespace=6,
                gsrsearch=query + (" filetype:video" if provider == "commons" else " filetype:bitmap"),
                gsrlimit=12,
                prop="imageinfo",
                iiprop="url|size|extmetadata",
                iiextmetadatafilter="LicenseShortName|Artist|ImageDescription",
                format="json",
            ),
            commons,
        ),
    }["commons" if provider == "photos" else provider]
    if page != 1:
        if provider not in ("stills", "nasa") or type(page) is not int or not 2 <= page <= 4:
            raise ValueError("Invalid archive page")
        values["page"] = page
    blob = await budget.get("https://" + host + API[host] + "?" + urlencode(values), catalog=True)
    found = []
    try:
        for record in parse(json.loads(blob)):
            if record.title and all(allowed(url) for url in record.urls):
                found.append(record)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, RecursionError):
        pass
    return found
