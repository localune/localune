"""Plan around available primary imagery. Treat catalog labels as leads, never as sources."""

import asyncio
import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from functools import partial

import av
from PIL import Image

from app.episode_catalog import MIB, lookup
from app.episode_stock import motion, photograph, sample_reel
from app.providers import ProviderError


@dataclass
class Scout:
    budget: object
    terms: list
    items: list
    titles: list


def terms(text):
    return {
        t.removesuffix("s") if len(t) > 4 else t
        for t in re.findall(r"[^\W_]+", text.casefold())
        if (len(t) > 3 or t.isdigit()) and t not in STOP
    }


STOP = set(
    "this that with over from into because have will been when their which about there they were each some would after before under other first through same then than more during back while between where inside these what being could around without instead scene shot light image photo frame view focus video zoom above slow close showing camera shows right foreground background side move pan detail black white looking dark bright angle stand left moving just near high seen still time across like even".split()
)


def inventory(items, anchor):
    """Favor event-specific records. Do not let alternate scans take over the board."""
    unique = {}
    aliases = set()
    title_counts = Counter()
    for c in items:
        alias = c.page.casefold() if c.provider == "NASA" else c.page
        if alias in aliases or title_counts[c.title] >= 3:
            continue
        if re.search(r"\bportrait\b", c.title, re.I) and not re.search(
            r"\b(crew|team|group|staff)\b", c.title, re.I
        ):
            continue
        if re.search(
            r"\b(?:logo|emblem|replica|artist.s concept|commemorative|tribute|anniversary|museum exhibit|press conference|press kit)\b",
            c.title,
            re.I,
        ):
            continue
        aliases.add(alias)
        title_counts[c.title] += 1
        unique[c.page] = c

    def score(c):
        title = terms(c.title)
        desc = terms(c.description)
        return (anchor <= title, anchor <= title | desc, len(anchor & title), len(anchor & desc), c.video)

    return sorted(unique.values(), key=score, reverse=True)


async def scout_story(ask, pages, headline, save, budget):
    from app.episode_archive import SUBJECTS, guarded, public_subjects

    try:
        ideas = await ask(SUBJECTS, {"title": headline, "lines": [p["text"][:1500] for p in pages]}, 450)
    except (ValueError, ProviderError):
        ideas = {}
    values = ideas.get("subjects")
    queries = public_subjects([headline, *(values if isinstance(values, list) else [])], pages)
    items = []

    async def check():
        await save("research", archive_catalog_size=len(items))

    if queries:
        from app.episode_reels import find_reels

        items.extend(await guarded(find_reels(budget, queries[0]), check))

    for i, query in enumerate(queries):
        if budget.requests < 40:
            break
        providers = (
            ["nasa", "stills", "openverse", "commons", "photos"]
            if not i
            else ["stills", "openverse", "commons", "photos"]
        )
        groups = await guarded(asyncio.gather(*(lookup(budget, k, query) for k in providers)), check)
        for group in groups:
            items.extend(group)
        if i == 0 and len(groups[1]) >= 45:
            for page in range(2, 5):
                if budget.requests < 40:
                    break
                batch = await guarded(lookup(budget, "stills", query, page=page), check)
                items.extend(batch)
                if len(batch) < 25:
                    break
    ranked = inventory(items, terms(queries[0]) if queries else set())
    # Condense competing scans and angles into distinct leads for the writer.
    leads = []
    subjects = []
    for c in ranked:
        subject = terms(c.title)
        if not subject or any(len(subject & seen) / len(subject | seen) > 0.62 for seen in subjects):
            continue
        leads.append(c.title)
        subjects.append(subject)
        if len(leads) == 40:
            break
    titles = leads
    await save("research", archive_catalog_size=len(ranked), visual_leads=titles)
    return Scout(budget, queries, ranked, titles)


def connections(parts, items, anchor):
    """Rank possible uses, retaining alternate cuts for the independent vision pass."""
    scenes = {}
    for pi, part in enumerate(parts):
        for i, b in enumerate(part["beats"]):
            scenes[pi, i] = (terms(b["line"]), terms(b["shot"]), terms(" ".join(b.get("phrases", []))))
    frequencies = Counter(t for line, shot, _ in scenes.values() for t in line | shot)
    links = {}
    for c in items:
        title = terms(c.title)
        detail = terms(c.description)
        specific = bool(anchor and anchor <= title | detail)
        if (
            anchor
            and (anchor - title)
            and any(t.isdigit() for t in anchor - title)
            and any(t.isdigit() for t in title)
            and not specific
        ):
            continue

        def weight(group):
            return sum(1 + 5 / (1 + frequencies[t]) for t in group)

        options = []
        for key, (line, shot, phrases) in scenes.items():
            shared = ((line | shot) & (title | detail)) - anchor
            if not any(t.isalpha() for t in shared) and not (specific and (line | shot) & anchor):
                continue
            score = (
                weight(shared & line) * 2
                + weight(shared & shot)
                + weight(shared & title) * 2
                + weight(shared & phrases) * 2
                + int(specific) * 10
                + int(c.video) * 2
            )
            options.append((round(score, 2), key))
        if options:
            links[c] = sorted(options, reverse=True)[:14]
    return links


async def fill_catalog(scout, parts, pages, ask, check):
    """Search for missing subjects after the actual script exists.

    The private brief, shot directions and Library data never become queries.
    Cap the entire episode, including shorts and scheduled productions.
    """
    from app.episode_archive import guarded, public_subjects

    missing = []
    names = set(scout.terms)
    catalog = list(scout.items)
    base = terms(scout.terms[0]) if scout.terms else set()
    links = connections(parts, catalog, base)
    covered = Counter(key for pairs in links.values() for score, key in pairs if score >= 45)
    for p, part in enumerate(parts):
        for i, b in enumerate(part["beats"]):
            if covered[p, i] < 3:
                missing.append(dict(line=b["line"], subject=b["shot"][:165]))
    if not missing:
        return
    for start in range(0, len(missing), 12):
        if len(names) >= 17 or scout.budget.requests < 45:
            break
        try:
            reply = await ask(
                """For each shot suggest a search for the real archival image of the people as a group, vehicle, location or physical object in that scene. Prefer the actual public event plus the specific subject in one concise noun phrase. No personal names, no imagined details. Copy each phrase contiguously from the public record. Return {"subjects":["noun phrase"]} in priority order.""",
                {"public_subject": scout.terms[:1], "shots": missing[start : start + 12]},
                520,
            )
        except (ValueError, ProviderError):
            continue
        additions = public_subjects(reply.get("subjects"), pages)
        for query in additions:
            if len(names) >= 17 or scout.budget.requests < 45:
                break
            if query in names:
                continue
            names.add(query)
            scout.terms.append(query)
            providers = ["stills", "photos", "openverse"]
            result = await guarded(
                asyncio.gather(*(lookup(scout.budget, k, query) for k in providers)), check
            )
            for batch in result:
                catalog.extend(batch)
    scout.items = inventory(catalog, base)


def motion_board(parts, items, anchor):
    """Match the event here. Only a later frame inspection can place an individual shot."""
    if not anchor:
        return {}
    slots = [(p, i) for p, part in enumerate(parts) for i in range(len(part["beats"]))]
    if not slots:
        return {}
    records = {}
    for item in items:
        if not item.video or not anchor <= terms(item.title):
            continue
        # A compilation naming several numbered events needs a more specific caption.
        numbered = re.findall(r"([a-z]+)[ -]+([0-9]+)\b", item.title.casefold())
        if any(t.isdigit() for t in anchor) and any(
            word in anchor and number not in anchor for word, number in numbered
        ):
            continue
        records[item] = [(1, key) for key in slots]
    return records


def film_priority(item):
    """Prefer broad coverage and raw rushes over clips of a single event."""
    text = terms(item.title)
    raw = bool(text & {"onboard", "footage", "reel", "rushes", "film", "broll"})
    return (
        raw,
        len(item.description) > 240,
        item.page.startswith("https://archive.org/"),
        len(item.description),
        item.page,
    )


async def develop(scout, parts, ask, save, check, store, *, cache=None, pages=(), groups=False):
    from app.episode_archive import guarded
    from app.episode_paper_edit import arrange

    budget = scout.budget
    anchor = terms(scout.terms[0]) if scout.terms else set()
    links = connections(parts, scout.items, anchor)
    reels_by_scene = motion_board(parts, scout.items, anchor)
    links = {c: pairs for c, pairs in links.items() if c not in reels_by_scene}
    guard = partial(guarded, check=check)
    if pages and scout.terms and links:
        links = await arrange(ask, scout.terms[0], pages, parts, links, groups=groups)
    links.update(reels_by_scene)
    await save(
        "archive",
        archive=[],
        archive_matched=len(links),
        archive_captions={c.page: c.description for c in links},
    )
    pool = set(links)
    used = Counter()
    seen = []
    records = []
    failed = 0
    reels = 0
    errors = (
        ValueError,
        OverflowError,
        OSError,
        EOFError,
        av.error.FFmpegError,
        Image.DecompressionBombError,
        IndexError,
        ZeroDivisionError,
    )
    # Cached items never consume the HTTP budget. Refresh all placements
    # and run a new blind inspection against the new script.
    from app.episode_paper_edit import PORTRAIT

    def cache_priority(c):
        return bool(PORTRAIT.search(c.title)), c.video, film_priority(c) if c.video else (), max(links[c])

    for item in sorted(links, key=cache_priority, reverse=True):
        prior = (cache or {}).get(item.page, [])
        if not prior:
            continue
        if len(records) >= 80:
            continue
        if item not in reels_by_scene or len(prior) >= 28:
            pool.discard(item)
        options = [list(key) for _, key in sorted(links[item], reverse=True)]
        pi, index = options[0]
        for record in sorted(prior, key=lambda r: -r["frames"])[:24]:
            if len(records) >= 80 or (item.video and len(records) >= 56):
                break
            records.append({**record, "part": pi, "scene": index, "options": options})
            used[pi, index] += 1
    reused = len(records)
    await save("archive", archive=list(records), archive_reused=reused, archive_catalog_size=len(scout.items))
    while pool and budget.requests and budget.remaining > 1024 and len(records) < 120:
        # Spread first choices across the whole film and the shorts before filling backups.
        def priority(c):
            priority_reel = c in reels_by_scene and reels < 6 and budget.requests > 15
            return (
                priority_reel,
                film_priority(c)[:2] if priority_reel else (),
                not bool((cache or {}).get(c.page)) if priority_reel else False,
                film_priority(c) if priority_reel else (),
                max(s / (1 + used[key]) for s, key in links[c]),
                c.page,
            )

        item = max(pool, key=priority)
        pool.remove(item)
        options = sorted(links[item], key=lambda r: r[0] / (1 + used[r[1]]), reverse=True)
        samples = []
        if item.video and item.provider in {"NASA", "NARA"}:
            if reels >= 6 or budget.remaining < 60 * MIB or budget.requests <= 15:
                continue
            avoid = [r["source_start"] for r in (cache or {}).get(item.page, [])]
            count = (17, 24, 7, 5, 4, 3)[reels]
            reels += 1
            for url in item.urls[:3]:
                try:
                    samples = await sample_reel(budget, url, guard, count=count, avoid=avoid)
                except errors:
                    continue
                if samples:
                    break
        else:
            for url in item.urls[:2]:
                data = await guard(budget.get(url))
                if not data:
                    continue
                try:
                    take = await guard(asyncio.to_thread(motion if item.video else photograph, data))
                except errors:
                    continue
                samples = [(take, hashlib.sha256(data).hexdigest(), None)]
                break
        saved = False
        for take, digest, spans in sorted(samples, key=lambda row: -row[0].frames):
            if len(records) >= 120 or any((take.signature ^ prev).bit_count() <= 5 for prev in seen):
                continue
            seen.append(take.signature)
            pi, index = options[0][1]
            info = dict(
                part=pi,
                scene=index,
                provider=item.provider,
                title=item.title,
                page=item.page,
                creator=item.creator,
                rights=item.rights,
                medium="video" if item.video else "photo",
                source_sha256=digest,
                source_url=url,
                source_ranges=spans,
                source_start=take.start,
                center=take.center,
                frames=take.frames,
                options=[list(key) for _, key in options],
            )
            identity = await store(take, info)
            records.append({**info, "artifact_id": identity})
            used[pi, index] += 1
            saved = True
            await save("archive", archive=list(records), archive_requests_left=budget.requests)
        failed += int(not saved)
    await save(
        "directed",
        archive=records,
        archive_queries=len(scout.terms),
        archive_rejections=failed,
        archive_requests_left=budget.requests,
    )
