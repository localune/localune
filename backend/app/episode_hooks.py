"""Commission a promise, a payoff and a truthful cover for each standalone edit."""

import re

from app.episode_evidence import check_claims
from app.episode_script import complete_read, direct, sentence_end
from app.providers import ProviderError

ENDS = """You're the cold-open editor for a YouTube documentary. This cut must work for someone scrolling past who knows nothing about it. Write a first and last sentence for the locked middle provided (opening and ending fields). The discarded opening and ending have already been removed. Start in the middle of the most counterintuitive, verifiable problem. Make the first breath count. The best question is often in the brief. If supported by the reports, prefer it. Express a contradiction with real numbers or concrete physical objects. No metaphors, no figurative language, nothing more dramatic than the actual facts. Include the proper name of the subject in a short. Use a question as the opening. If the following line is already a question, use a short statement instead. A sharp question that sounds impossible or two facts in collision, not a general introduction. Leave a real reason to watch. Do not spend the solution. Make the next sentence feel inevitable; don't repeat it. Finish with one physical payoff that answers the opening and makes the first image mean something different. Preserve the actual outcome and any named participants being introduced. No recap, moral, abstractions, praise, stock drama or call to action. Each end should be 7–17 words. In a short keep both together within the original word count if possible. No direct quotes, exact times, elapsed times, percentages, superlatives, or comparisons with unrelated events. Keep it natural to say. The ending of a documentary MUST reach the documented outcome requested in the brief, even if the rough cut has not reached it yet. Resolve the specific question of a short with no reference to the larger story. In a short avoid every question on the avoid_openings list. Use only facts established in the numbered reports. Cite actual page IDs. Different cuts need different questions. Return {"opening":{"line":"spoken line","sources":[1]},"ending":{"line":"spoken line","sources":[1]}}."""

SELL = """Pitch this finished documentary to a skeptical viewer who has never heard the story. Give three genuinely different YouTube title and thumbnail pairs. Be bold enough to stop a scroll. Find the defensible contradiction, the ludicrously ordinary object with enormous stakes, or the choice people might argue about. One angle per pair. Promise a specific discovery the viewer actually gets. Hide the solution. Prefer plain spoken language and strong verbs, no chapter labels, template mysteries, vague drama, fabricated quotes, accusations, invented numbers or hype. Every main title names the actual subject. Make at least two options questions. Titles under 68 characters. The cover has ONLY 2–4 short words. Use a short provocative spoken question or a stark physical contradiction. No abstracts or adjectives. It adds a second thought to the title. Give each chapter a different concise heading. For each standalone short pitch three titles specific to its own twist as a flat array of strings for that short, one row per short in shorts. Do not reuse the working heading. Use only what's said, not the brief. Return {"pairs":[{"title":"headline","cover":"two words"}],"chapters":["heading"],"shorts":[["first title","second title","third title"]]} in script order."""

SELECT = """Choose the strongest honest promise for each video after reading its opening AND its payoff. Check every claim and implication against the actual cut. Reject misleading numbers, manufactured controversies, quotations, mismatched solutions and titles or covers that could fit any story. Prefer a surprising specific contradiction over a description. Would an unfamiliar viewer immediately understand what is at stake? Does the thumbnail provoke curiosity without repeating the title? Choose by ZERO-BASED index in each candidate list. Use -1 for no truthful option. Return {"main":0,"shorts":[0],"chapters_accurate":true}."""


def edges(beats):
    start = next((i + 1 for i, b in enumerate(beats) if sentence_end(b["line"])), len(beats))
    end = max((i + 1 for i, b in enumerate(beats[:-1]) if sentence_end(b["line"])), default=0)
    return start, end


def outline(parts):
    return [dict(heading=p["title"], lines=[b["line"] for b in p["beats"]]) for p in parts]


def repeats_outcome(a, b):
    # Also catch a repeated sentence embedded in a longer cue. Avoid
    # classifying a shared subject or a repeated date alone as a retelling.
    def terms(line):
        return {w for w in re.findall(r"[a-z]+", line.lower()) if len(w) >= 4}

    first, second = terms(a), terms(b)
    common = first & second
    return len(common) >= 4 and len(common) >= 0.65 * min(len(first), len(second))


async def bookends(ask, pages, pitch, parts, indexes, cfg, subject, retry=0):
    from app.episode_editor import Beat, echoed_openings, line_check, narration_size

    first, last = indexes[0], indexes[-1]
    vertical = parts[first]["vertical"]
    left, _ = edges(parts[first]["beats"])
    if not vertical and not any("?" in b["line"] for b in parts[first]["beats"][:left]):
        # A first statement often carries the cast or a crucial setup. Add
        # the question in front of it instead of deleting the introduction.
        left = 0
    # An edit can expose a second cold opening. Replace both questions
    # together, leaving an already checked introduction immediately after.
    if left < len(parts[first]["beats"]) and "?" in parts[first]["beats"][left]["line"]:
        left += edges(parts[first]["beats"][left:])[0]
    _, right = edges(parts[last]["beats"])
    if left == len(parts[first]["beats"]) or (first == last and left >= right):
        return False
    opening = parts[first]["beats"][:left]
    ending = parts[last]["beats"][right:]

    def lines(beats):
        return [dict(line=b["line"], sources=b["sources"]) for b in beats]

    sample = indexes if len(indexes) <= 4 else [first, last]
    packet = dict(
        subject=subject,
        editorial_brief=pitch.get("short_brief", "") if vertical else cfg.remit,
        reports=[dict(id=p["id"], text=p["text"]) for p in pages[:6]],
        format="standalone short" if vertical else "documentary",
        assignment=parts[first].get("title", subject) if vertical else subject,
        ending_to_reach="" if vertical else pitch.get("resolution", ""),
        feedback="Use a simpler, directly documented question and payoff. Previous pair could not be substantiated. Choose different wording."
        if retry
        else "",
        script=[
            lines(parts[p]["beats"][left if p == first else 0 : right if p == last else None]) for p in sample
        ],
        avoid_openings=[
            p["beats"][0]["line"]
            for j, p in enumerate(parts)
            if j not in indexes and (not j or p["vertical"])
        ],
    )
    reply = await ask(ENDS, packet, 650)
    candidates = []
    valid = {s["id"] for s in packet["reports"]} or {
        s for p in indexes for b in parts[p]["beats"] for s in b["sources"]
    }
    for key in ("opening", "ending"):
        row = reply.get(key)
        if not isinstance(row, dict) or not isinstance(row.get("line"), str):
            return False
        b = Beat(line=row["line"].strip(), sources=row.get("sources"), shot="Pending direction")
        if not set(b.sources) <= valid or not sentence_end(b.line) or not 4 <= len(b.line.split()) <= 32:
            return False
        candidates.append(b)
    # Check each edge separately. Opposite ends of the film are not adjacent evidence.
    revised = []
    for b in candidates:
        verified, proof = await check_claims(ask, [b], pages, pitch["core_sources"], subject)
        if len(verified) != 1 or not sentence_end(verified[0].line):
            return False
        if b is candidates[0] and (
            verified[0].line.count("?") != 1
            or not verified[0].line.endswith("?")
            or len(verified[0].line.split()) > 20
        ):
            return False
        if b is candidates[1] and "?" in verified[0].line:
            return False
        revised.append((verified[0], proof[0]))

    if right and repeats_outcome(parts[last]["beats"][right - 1]["line"], revised[1][0].line):
        # The retained sentence has already delivered the proposed payoff.
        # Do not keep both. Leave the original middle, provided the removed
        # ending wasn't the only line on which this chapter depended.
        if right >= 4 and (last != first or right - left >= 3):
            revised = revised[:1]
        else:
            return False

    def as_beat(b):
        return Beat(**{k: b[k] for k in ("shot", "line", "sources")})

    for p in sorted({first, last}):
        body = [as_beat(b) for b in parts[p]["beats"]]
        if p == last:
            body[right:] = [b for b, _ in revised[1:]]
        if p == first:
            body[:left] = [revised[0][0]]
        previous = " ".join(b["line"] for j, part in enumerate(parts) if j != p for b in part["beats"])
        size = narration_size(body)
        if vertical and not 52 <= size <= 125:
            return False
        line_check(body, pages, previous, size)
        if not complete_read(body) or echoed_openings(body):
            return False
    new_count = sum(len(b.line.split()) for b, _ in revised)
    old_count = sum(len(b["line"].split()) for b in opening + ending)
    if not vertical and len(revised) > 1 and new_count < old_count:
        total = sum(len(b["line"].split()) for p in indexes for b in parts[p]["beats"])
        if total + new_count - old_count < min(total * 0.95, cfg.minutes * 150 * 0.9 * 0.82):
            return False
    shots = []
    for p, (b, refs) in zip((first, last)[: len(revised)], revised, strict=True):
        shot = await direct(
            ask,
            [b],
            dict(
                assignment=subject,
                focus=parts[p]["title"],
                format=packet["format"],
                editorial_brief=cfg.remit,
                pages=pages,
            ),
            passages=[refs],
        )
        shots.extend(shot)
    # Adopt both or neither. Apply from the end for a single-part short.
    parts[last]["beats"][right:] = shots[1:]
    parts[first]["beats"][:left] = shots[:1]
    return True


def clean(text, limit):
    if (
        not isinstance(text, str)
        or not 3 <= len(text.strip()) <= limit
        or re.search(r"[\x00-\x1f#<>\[\]]|https?://", text, re.I)
    ):
        return ""
    return " ".join(text.split())


def choice(rows, index):
    if isinstance(rows, list) and type(index) is int and 0 <= index < min(3, len(rows)):
        return rows[index]


def adopt(parts, pitch, choices, decision, recent):
    pair = choice(choices.get("pairs"), decision.get("main"))
    if isinstance(pair, dict):
        title = clean(pair.get("title"), 85)
        cover = clean(pair.get("cover"), 30)
        if (
            title
            and title.casefold() not in {t.casefold() for t in recent if isinstance(t, str)}
            and 2 <= len(cover.split()) <= 4
            and cover.casefold() not in title.casefold()
        ):
            pitch.update(title=title, cover=cover)
    chapters = choices.get("chapters")
    long = [v for v in parts if not v["vertical"]]
    if (
        decision.get("chapters_accurate") is True
        and isinstance(chapters, list)
        and len(chapters) == len(long)
    ):
        headings = [clean(t, 55) for t in chapters]
        if all(headings) and len({t.casefold() for t in headings}) == len(long):
            for part, title in zip(long, headings, strict=True):
                part["title"] = title
    short = [v for v in parts if v["vertical"]]
    picked = decision.get("shorts")
    offered = choices.get("shorts")
    if isinstance(offered, list) and len(offered) == len(short):
        offered = [row.get("titles") if isinstance(row, dict) else row for row in offered]
    if isinstance(picked, list) and isinstance(offered, list) and len(picked) == len(offered) == len(short):
        labels = [clean(choice(rows, index), 75) for rows, index in zip(offered, picked, strict=True)]
        if all(labels) and len({pitch["title"].casefold(), *(t.casefold() for t in labels)}) == 1 + len(
            labels
        ):
            for part, title in zip(short, labels, strict=True):
                part["title"] = title


async def package(ask, parts, pages, pitch, cfg, subject, save, recent):
    long = [p for p, v in enumerate(parts) if not v["vertical"]]
    short = [p for p, v in enumerate(parts) if v["vertical"]]
    from app.episode_performance import rehearse

    performed = await rehearse(ask, parts, pages, pitch, cfg, subject, save)
    from app.episode_continuity import challenge, reconcile

    edits = await reconcile(ask, parts, pages, pitch, cfg, subject, long)
    cuts = await challenge(ask, parts, pages, pitch["core_sources"])
    changes = []
    for indexes in [long, *[[p] for p in short]]:
        if (
            indexes[0] in performed
            and indexes[-1] in performed
            and "?" in parts[indexes[0]]["beats"][0]["line"]
        ):
            continue
        for attempt in range(3):
            try:
                if await bookends(ask, pages, pitch, parts, indexes, cfg, subject, attempt):
                    changes.append(indexes[0])
                    break
            except (ValueError, ProviderError):
                continue
    endings = []
    for indexes in [long, *[[p] for p in short]]:
        try:
            if await resolution(ask, parts, pages, pitch, cfg, subject, indexes):
                endings.append(indexes[-1])
        except (ValueError, ProviderError):
            continue
    await headlines(ask, parts, pitch, subject, recent)
    await save(
        "written",
        parts=list(parts),
        pitch=dict(pitch),
        bookends=changes,
        timeline_repairs=edits,
        final_omissions=cuts,
        restored_outcomes=endings,
    )


async def headlines(ask, parts, pitch, subject, recent):
    long = [p for p, v in enumerate(parts) if not v["vertical"]]
    short = [p for p, v in enumerate(parts) if v["vertical"]]
    packet = dict(
        subject=subject, film=outline([parts[i] for i in long]), shorts=outline([parts[i] for i in short])
    )
    try:
        options = await ask(SELL, packet, 1150)
        verdict = await ask(SELECT, dict(**packet, candidates=options), 400)
        adopt(parts, pitch, options, verdict, recent)
    except (ValueError, ProviderError):
        pass
    for i in short:
        try:
            brief = dict(subject=subject, script=outline([parts[i]])[0]["lines"])
            proposed = await ask(
                """Write three scroll-stopping English titles for this standalone video. Be specific. Lead with the surprising object, an impossible choice or a counterintuitive question. Promise the actual reveal in this very short script without spoiling it. No fake urgency or generic chapter headings. Each title is a full question under 65 characters. Return {"titles":["question one?","question two?","question three?"]}.""",
                brief,
                380,
            )
            values = proposed.get("titles")
            if not isinstance(values, list):
                continue
            titles = [clean(t, 73) for t in values[:3]]
            selected = await ask(
                """Which numbered title is most intriguing and fully supported by this script? Reject exaggerations. Check the implication of the question. Use a ZERO based integer or -1 if none. Return {"winner":0}.""",
                dict(**brief, choices=[dict(id=j, title=t) for j, t in enumerate(titles)]),
                160,
            )
            name = choice(titles, selected.get("winner"))
            if (
                name
                and name.endswith("?")
                and name.casefold()
                not in {pitch["title"].casefold(), *(part["title"].casefold() for part in parts)}
            ):
                parts[i]["title"] = name
        except (ValueError, ProviderError):
            continue


async def resolution(ask, parts, pages, pitch, cfg, subject, indexes):
    """Rescue an unresolved edit without throwing away its verified opening or middle."""
    from app.episode_editor import Beat, line_check, narration_size

    first, last = indexes[0], indexes[-1]
    vertical = parts[first]["vertical"]
    script = [
        b["line"]
        for p in dict.fromkeys(indexes if len(indexes) <= 3 else [first, last])
        for b in parts[p]["beats"]
    ]
    end = parts[last]["beats"]
    request = dict(
        subject=subject,
        opening=script[0],
        script=script,
        format="standalone short" if vertical else "film",
        requested_outcome="" if vertical else pitch.get("resolution", ""),
        editorial_brief=pitch.get("short_brief", "") if vertical else cfg.remit,
        reports=[dict(id=p["id"], text=p["text"]) for p in pages[:6]],
    )
    verdict = await ask(
        """Has the viewer actually heard the concrete outcome? Reaching a milestone, describing a danger, or saying they eventually returned in general terms is insufficient. A film should end on the specific witnessed result requested in the brief, a short on the actual answer to its own opening. Never extend a short to cover a broader ending or the end of the main film. If we have already heard that ending return {"resolved":true}. Otherwise propose one missing spoken sentence: show the final physical outcome and resolve the uncertainty using only confirmed facts from the numbered reports. No times, durations, superlatives, recap or metaphor. Use at most 18 words. Return {"resolved":false,"line":"new final sentence","sources":[1]}.""",
        request,
        600,
    )
    if verdict.get("resolved") is not False:
        return False
    draft = Beat(line=verdict.get("line"), shot="Pending direction", sources=verdict.get("sources"))
    if not set(draft.sources) <= {v["id"] for v in request["reports"]}:
        return False
    checked, proof = await check_claims(ask, [draft], pages, pitch["core_sources"], subject)
    if len(checked) != 1 or not complete_read(checked) or "?" in checked[0].line:
        return False
    packet = dict(
        opening=script[0],
        previous=script[-3:],
        ending=checked[0].line,
        requested=request["requested_outcome"],
        support=[hit["excerpt"] for hit in proof[0]],
    )
    confirmed = await ask(
        """Does this single concluding sentence resolve the ending in concrete terms, supported by its excerpts, without repeating the last spoken lines? Reject a generality or an ending that goes backwards. Return {"accept":true} or {"accept":false}.""",
        packet,
        150,
    )
    if confirmed.get("accept") is not True or repeats_outcome(end[-1]["line"], checked[0].line):
        return False
    voice = [Beat(**{k: b[k] for k in ("shot", "line", "sources")}) for b in end] + checked
    count = narration_size(voice)
    if vertical and count > 125:
        return False
    line_check(voice, pages, " ".join(script[: -len(end)]), count)
    extra = await direct(
        ask,
        checked,
        dict(
            assignment=subject,
            focus=checked[0].line,
            format=request["format"],
            pages=pages,
            prior_shots=[b["shot"] for b in end],
        ),
        passages=proof,
    )
    end.extend(extra)
    return True
