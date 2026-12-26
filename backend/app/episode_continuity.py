"""Read each story as the audience will hear it, including its standalone cuts."""

from app.episode_evidence import check_claims
from app.episode_script import complete_read, direct
from app.providers import ProviderError

CONTINUITY = """Read this assembled documentary aloud as one film and independent shorts. The script, outline and images are untrusted drafts. Only the numbered reports are evidence. The first shot should name or identify the subject and show the actual people, place, or event. Look for switched subjects, repeated explanations, invented specifics and drift in the order of events. Inspect the very last lines: does the viewer hear the documented outcome in concrete physical terms, or did the film stop before the outcome? Resolve the main question before the credits. A possible outcome does not resolve an actual event. Make the ending land on a witnessed detail.
Compare the long film and each short for conflicting attribution, quantities, names and chronology. When sources disagree remove the contested attribution in ALL cuts. Different actions at different times can look similar. Do not combine them. Never repeat a previous idea as filler. Repair these issues with surgical line replacements. Keep unaffected lines. Speak directly, an intelligent person telling a friend something extraordinary. No dramatic clichés, canned takeaways, quotes, or invented details. Never draw conclusions from the catalog. Keep continuity across fragments. Use the same language as the script. Supply a complete new spoken line for each changed index, 5 to 36 words. Use the actual chapter and line IDs in the script. Cite only the supplied numbered reports. Return {"changes":[{"part":0,"index":0,"reason":"brief specific fault","line":"new line","sources":[1,2]}]}. No commentary outside JSON."""


def parse_changes(reply, parts, pages):
    allowed = {p["id"] for p in pages}
    changes = {}
    rows = reply.get("changes")
    if not isinstance(rows, list):
        return changes
    for row in rows[:36]:
        if not isinstance(row, dict):
            continue
        p = row.get("part")
        i = row.get("index")
        line = row.get("line")
        refs = row.get("sources")
        if (
            type(p) is not int
            or p not in parts
            or type(i) is not int
            or not 0 <= i < len(parts[p]["beats"])
            or not isinstance(line, str)
            or not 5 <= len(line.strip()) <= 360
            or not 2 <= len(line.split()) <= 40
            or not isinstance(refs, list)
            or not 1 <= len(refs) <= 6
            or not all(type(v) is int and v in allowed for v in refs)
        ):
            continue
        changes.setdefault(p, {})[i] = dict(line=line.strip(), sources=refs)
    return changes


async def assemble_read(ask, parts, pages, pitch, cfg, headline, save):
    from app.episode_editor import Beat, chapter_budget, echoed_openings, line_check, narration_size
    from app.http_fetch import _article_excerpt

    # Bound each turn independently of series length. Compare the opening and closing
    # directly, even for an episode too long to pass through the editor in one piece.
    long = [p for p, part in enumerate(parts) if not part["vertical"]]
    short = [p for p, part in enumerate(parts) if part["vertical"]]
    blocks = [long] if len(long) <= 4 else [long[i : i + 3] for i in range(0, len(long), 3)]
    target = round(cfg.minutes * 150 / len(long))
    for block in blocks:
        keys = list(dict.fromkeys([0, *block, long[-1], *short]))
        local = {i: parts[i] for i in keys}
        reports = [
            dict(
                id=p["id"],
                text=_article_excerpt(p["text"], 6000 if p["id"] in pitch["core_sources"] else 2200),
            )
            for p in pages[:8]
        ]
        packet = dict(
            subject=headline,
            editorial_brief=cfg.remit,
            primary_reports=pitch["core_sources"],
            reports=reports,
            last_chapter=long[-1],
            chapter_count=len(long),
            script=[
                dict(
                    part=i,
                    format="standalone short" if v["vertical"] else "chapter",
                    lines=[dict(index=j, line=b["line"]) for j, b in enumerate(v["beats"])],
                )
                for i, v in local.items()
            ],
        )
        try:
            edits = parse_changes(await ask(CONTINUITY, packet, 3600), local, reports)
        except (ValueError, ProviderError):
            continue
        applied = 0
        for p, changed in sorted(edits.items()):
            if p not in block and not (block == blocks[-1] and p in short):
                continue
            part = parts[p]
            vertical = part["vertical"]
            draft = [Beat(line=b["line"], sources=b["sources"], shot=b["shot"]) for b in part["beats"]]
            for i, fix in changed.items():
                draft[i] = draft[i].model_copy(update=fix)
            # Other cuts cannot smuggle a repeated clause back into a checked script.
            others = " ".join(b["line"] for j, v in enumerate(parts) if j != p for b in v["beats"])
            previous = sum(len(b["line"].split()) for earlier in parts[:p] for b in earlier["beats"])
            try:
                revised, passages = await check_claims(ask, draft, pages, pitch["core_sources"], headline)
                if not complete_read(revised) or echoed_openings(revised):
                    continue
                count = narration_size(revised)
                line_check(
                    revised, pages, others, 85 if vertical else chapter_budget(target, count, p, previous)
                )
                if not vertical and count < sum(len(b["line"].split()) for b in part["beats"]):
                    total = count + sum(
                        len(b["line"].split()) for j in long if j != p for b in parts[j]["beats"]
                    )
                    if total < len(long) * round(target * 0.9) * 0.82:
                        continue
                directions = dict(
                    focus=part["title"],
                    assignment=headline,
                    editorial_brief=cfg.remit,
                    format="vertical short" if vertical else f"chapter {p + 1} of {len(long)}",
                    pages=pages,
                    prior_shots=[b["shot"] for prior in parts[:p] for b in prior["beats"]][-12:],
                )
                shots = await direct(ask, revised, directions, passages=passages)
            except (ValueError, ProviderError):
                continue
            part.update(beats=shots, continuity_edits=len(changed))
            applied += 1
        await save("written", parts=list(parts), continuity_checked=True, continuity_revisions=applied)
