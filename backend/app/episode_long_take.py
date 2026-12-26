"""Plan the whole voice track in one sitting, then bind evidence and assign cameras."""

SPOKEN = """You write and perform original English documentaries. Deliver ONLY the words that a warm, quick-witted human narrator will speak. You're telling a true story to a close friend. Put us in a real place, in a real crisis. Make it irresistible. Let us solve it with the protagonists through concrete physical details. Show us a problem, let us understand why the obvious answer won't work, then reveal what they did instead. Build several linked scenes, each driven by specific human action. Give ordinary things a surprising role. Name the subject explicitly. Anchor the opening in the central crisis itself. Avoid backstory. No metaphors or promotional language. No unsubstantiated absolute statements. Do not transfer a measurement, cause or critical event to a different phase. Avoid exact numbers unless essential and directly sourced. No claims of records or superlatives, rankings can change. Tell the central problem and the actual outcome directly. Avoid dramatic adjectives and unsupported historical reconstructions. Name the real people together immediately after the opening question. Speak one thought at a time. Use the same tense and clear nouns. Vary sentence length. Short lines build tension. Pause to teach the surprising science in plain words. No speeches about bravery, no clichés, no poetic filler, no rhetorical lists, no jargon, identifiers, exact clock times, measurements converted into different units or administrative details. Let actions do the work.
Read the supplied reports carefully. Only agreed facts. If there is a gap […] don't infer relative time or order across it. Never repeat or summarize. Use fresh language, never quote. No invented motives, dialogue, causes or facts. Give each detail only once. Keep the whole story in chronological order. Each paragraph should end on a problem which the next paragraph tackles. The last paragraph of the film reaches the real documented outcome requested in the brief, saving it for one beautiful final sentence which answers the opening question. Stop immediately. Each short tells a DIFFERENT single puzzle, no overview. End on the surprising solution to the short's own question.
Return a single FLAT JSON object. Use all requested fields, in order, each value a STRING of complete spoken words. No lists, directions, citations, sources or field labels in the speech."""


def layout(cfg, chapters):
    items = {
        "opening": "ONE concrete question under 15 words, naming the subject and the impossible problem."
    }
    for i in range(chapters):
        for j in range(4):
            where = (
                "Introduce the actual participants together by name in the first sentence. Begin mid-crisis, no earlier history, no preamble."
                if i + j == 0
                else "Continue the action."
            )
            if i == chapters - 1 and j == 3:
                where = "Bring the story to its actual conclusion. Save the outcome for the last line."
            items[f"scene_{i + 1}_{j + 1}"] = (
                f"{where} {round(cfg.minutes * 145 / chapters / 4)} words. Mix one long explanation with 3-5 shorter sentences."
            )
    for j in range(cfg.shorts):
        items[f"short_{j + 1}"] = (
            "One independent 80 word puzzle. Start with a question naming the subject. End on the answer."
        )
    return items


async def perform(ask, cfg, pitch, subject, pages, feedback=""):
    fields = layout(cfg, len(pitch["chapters"]))
    packet = dict(
        subject=subject,
        editorial_brief=cfg.remit,
        reports=[dict(publisher=p["publisher"], text=p["text"]) for p in pages[:4]],
        requested_fields=fields,
        feedback=feedback,
    )
    return await ask(SPOKEN, packet, 4000)


AUDIT = """You are an independent documentary fact checker. Evaluate each supplied spoken passage as a unit against the numbered excerpts. Other narration is never evidence. For each passage assemble numbered excerpt IDs that together establish every sentence. Check every quantity, comparison, location, attribution, physical component and cause. Beware of similar incidents, overstatement, changes of time or phase. Do not treat an unanswered question, planned action or missing evidence as an established event. Prefer the earliest primary sources, not dramatic retellings. Use evidence from two different publishers overall, even for one paragraph. Always cite the premise of a question. Remove dates or numbers supported only by a secondary retelling. Trim repeated sentences, preserve the specific final outcome. If anything is unsupported, supply an entire corrected paragraph, keeping the style, length and position, and citing the supporting excerpt IDs. Retain all names that are supported. Keep an opening question as a question. Keep the final outcome. Short active sentences, no quotes, no speculation, no generic substitute. Always paraphrase using your own English. Never quote a source or copy a sentence. If the paragraph is fine omit the correction. Return {"checks":[{"id":1,"refs":[1,2],"correction":"entire new spoken paragraph ONLY when essential"}]} in the same order. No other fields."""


def source_book(pages):
    entries = {}
    for p in pages[:4]:
        text = p["text"]
        start = 0
        while start < len(text):
            at = text.find(". ", start + 480, start + 820)
            stop = min(len(text), start + 750) if at < 0 else at + 1
            entries[len(entries) + 1] = dict(
                page=p["id"], start=start, end=stop, excerpt=text[start:stop].strip()
            )
            start = stop
    return entries


async def audit(ask, paragraphs, pages, book, feedback):
    publishers = {p["id"]: p["publisher"] for p in pages}
    packet = dict(
        correction_request=feedback,
        passages=[dict(id=j, text=v) for j, v in enumerate(paragraphs, 1)],
        excerpts=[dict(id=j, publisher=publishers[r["page"]], text=r["excerpt"]) for j, r in book.items()],
    )
    return await ask(AUDIT, packet, 2100)


def bind(result, paragraphs, book):
    """Only registered publisher excerpts can back a spoken paragraph."""
    from app.episode_quantities import ungrounded
    from app.episode_script import sentence_end

    rows = result.get("checks")
    if not isinstance(rows, list) or len(rows) != len(paragraphs):
        raise ValueError("Check each paragraph once.")
    verified = []
    for i, original in enumerate(paragraphs, 1):
        matches = [
            row for row in rows if isinstance(row, dict) and type(row.get("id")) is int and row["id"] == i
        ]
        if len(matches) != 1:
            raise ValueError("Use one-based paragraph IDs.")
        row = matches[0]
        ids = row.get("refs")
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= 14
            or any(type(j) is not int or j not in book for j in ids)
        ):
            raise ValueError(f"Give the excerpt IDs establishing paragraph {i} or correct it.")
        proof = [book[j] for j in dict.fromkeys(ids)]
        line = row.get("correction") or original
        if (
            not isinstance(line, str)
            or not 15 <= len(line.strip()) <= 1400
            or not sentence_end(line.strip())
            or ungrounded(line, proof)
        ):
            raise ValueError("Use complete, substantiated sentences.")
        if "?" in original.split(".")[0] and "?" not in line:
            raise ValueError("Keep the opening question.")
        verified.append((" ".join(line.split()), proof))
    return verified


async def screen_read(ask, checked, previous):
    """The final independent reviewer may strike a whole sentence, never add a claim."""
    from app.episode_script import sentence_end

    rows = []
    for i, (text, hits) in enumerate(checked):
        words = []
        for word in text.split():
            words.append(word)
            if sentence_end(word):
                rows.append(dict(id=len(rows), paragraph=i, line=" ".join(words)))
                words = []
        if words:
            raise ValueError("Incomplete paragraph in the reading.")
    result = await ask(
        """Independently verify these individual sentences. The only evidence is the collection of sources bound to their paragraph. The narration is NOT evidence. Reject sentences with unsupported comparisons, locations, incorrect timing, motives, quotes, unnecessary hyperbole, dramatic speculation presented as fact or an unjustified superlative. A record reported in historical material may since have been broken. Do not equate an initial plan with what actually happened. Reject a detail that is only a speculative question in the source. Look for switched subjects, different stages of an operation and repeated physical details. Keep accurate paraphrases and the natural questions. Pay special attention to the order of the final events. Identify by sentence id. Never rewrite. Return {"remove":[0,1]} with exact sentence IDs or an empty array if all supported.""",
        dict(
            previous_context_only=previous,
            script=rows,
            evidence=[
                dict(paragraph=i, excerpts=[v["excerpt"] for v in refs])
                for i, (_, refs) in enumerate(checked)
            ],
        ),
        650,
    )
    omit = result.get("remove")
    if not isinstance(omit, list) or any(type(i) is not int or not 0 <= i < len(rows) for i in omit):
        raise ValueError("Review by valid sentence IDs.")
    new = []
    for i, (text, hits) in enumerate(checked):
        kept = " ".join(r["line"] for r in rows if r["paragraph"] == i and r["id"] not in omit)
        if not kept or ("?" in text and "?" not in kept):
            raise ValueError("The opening or a whole paragraph lacks evidence.")
        new.append((kept, hits))
    return new


async def checked_read(ask, paragraphs, pages, book, previous):
    """Separate the continuity editor from the final source attribution."""
    pubs = {p["id"]: p["publisher"] for p in pages}
    note = ""
    for _ in range(3):
        data = await audit(ask, paragraphs, pages, book, note)
        try:
            checked = bind(data, paragraphs, book)
            if len({pubs[h["page"]] for _, hits in checked for h in hits}) < 2:
                raise ValueError(
                    "Use evidence from two different publishers where supported. Include their exact excerpt indices."
                )
            return await screen_read(ask, checked, previous)
        except ValueError as exc:
            note = str(exc)
    raise ValueError(note)


def cut(checked, short):
    from app.episode_editor import Beat
    from app.episode_script import segment

    markers = []
    pieces = []
    for n, (text, proof) in enumerate(checked):
        markers.extend([n] * len(text.split()))
        pieces.append(dict(text=text, sources=sorted({h["page"] for h in proof})))
    shots = segment(pieces, short)
    start = 0
    timed = []
    for row in shots:
        stop = start + len(row["line"].split())
        hits = {(h["page"], h["start"]): h for i in dict.fromkeys(markers[start:stop]) for h in checked[i][1]}
        timed.append((Beat(**row, shot="Pending direction"), list(hits.values())))
        start = stop
    return timed


async def polish(ask, lines, previous, section, pages, subject):
    packet = dict(
        subject=subject,
        position=section,
        previous_context_only=previous,
        passages=[dict(id=j, text=t) for j, t in enumerate(lines, 1)],
        evidence=[dict(publisher=p["publisher"], text=p["text"]) for p in pages[:4]],
    )
    response = await ask(
        """Read each passage with the documentary editor's ear. Improve the actual performance in conversational English. Think of one person listening. Use the same tense as the preceding passage. Keep the suspense and curiosity. Preserve the opening question and real participants by name. A conclusion must land on the physical outcome, then stop. Keep the listener moving through a coherent sequence of physical actions. Reduce hollow dramatics, metaphors, repeated exclamations, redundant recaps, false certainty and flat "they did this, they did that" rhythms. Prefer an actual human detail. Never let a figure, measurement or a technical term through if it doesn't explain the mechanism. Pay particular attention to the actual chronological order. Distinguish an object meant for one purpose but used for another. Check each claim, physical condition, comparison, time and location in the supplied evidence; no speculation. Questions in sources are not evidence of what happened. When a point is unsupported, leave it out or use a related firsthand detail. No invented superlatives, absolutes, sensations, times, achievements, activities, thoughts or quotes. Never copy a source sentence. Keep the exact passage numbers, approximate lengths and subject. Do not lose the specific action that resolves each problem. Do not remove the question from a short or an opening. Give a fresh concise chapter heading. Return {"title":"heading","passages":[{"id":1,"text":"complete spoken paragraph"}]}.""",
        packet,
        1950,
    )
    rows = response.get("passages")
    title = response.get("title")
    if not isinstance(rows, list) or len(rows) != len(lines):
        return "", lines
    new = []
    for i, old in enumerate(lines, 1):
        row = rows[i - 1]
        if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] != i:
            return "", lines
        value = row.get("text")
        if (
            not isinstance(value, str)
            or not 0.7 * len(old) <= len(value) <= len(old) * 1.32
            or ("?" in old and "?" not in value)
        ):
            value = old
        new.append(value)
    return title, new


async def freshen(ask, timed, pages, previous, core, subject):
    """Repair copied wording without discarding the other verified paragraphs."""
    from app.episode_editor import edit_lines, narration_size
    from app.episode_evidence import check_claims

    draft = [b for b, _ in timed]
    revised = await edit_lines(ask, list(draft), pages, previous, narration_size(draft))
    changed = [i for i, b in enumerate(revised) if b.line != draft[i].line]
    if changed:
        beats, refs = await check_claims(ask, [revised[i] for i in changed], pages, core, subject)
        if len(beats) != len(changed):
            raise ValueError("A revised claim needs a source.")
        for i, b, hits in zip(changed, beats, refs, strict=True):
            timed[i] = (b, hits)
    return timed


async def long_take(ask, cfg, pitch, subject, pages, save):
    from app.episode_editor import echoed_openings, line_check, narration_size
    from app.episode_hooks import clean
    from app.episode_performance import same_story
    from app.episode_script import complete_read, direct
    from app.providers import ProviderError

    chapters = len(pitch["chapters"])
    book = source_book(pages)
    feedback = ""
    for attempt in range(4):
        try:
            speech = await perform(ask, cfg, pitch, subject, pages, feedback)
            fields = layout(cfg, chapters)
            if any(
                not isinstance(speech.get(k), str) or not 10 <= len(speech[k].strip()) <= 1250 for k in fields
            ):
                raise ValueError("Return every requested string field.")
            groups = [[speech[f"scene_{i + 1}_{j + 1}"] for j in range(4)] for i in range(chapters)]
            groups[0][0] = speech["opening"].strip() + " " + groups[0][0].strip()
            groups.extend([[speech[f"short_{j + 1}"]] for j in range(cfg.shorts)])
            output = []
            headings = []
            previous = []
            for p, lines in enumerate(groups):
                short = p >= chapters
                if short and await same_story(ask, previous[chapters:], lines[0]):
                    raise ValueError("Give each short an unrelated physical problem with a unique solution.")

                heading, lines = await polish(
                    ask,
                    lines,
                    previous[-1][-620:] if previous and not short else "",
                    "standalone short" if short else f"chapter {p + 1} of {chapters}",
                    pages,
                    subject,
                )
                headings.append(clean(heading, 65))
                checked = await checked_read(
                    ask, lines, pages, book, previous[-1][-640:] if previous and not short else ""
                )
                timed = cut(checked, short)
                timed = await freshen(ask, timed, pages, " ".join(previous), pitch["core_sources"], subject)
                beats = [b for b, _ in timed]
                if not complete_read(beats) or echoed_openings(beats):
                    raise ValueError("Complete the spoken sentences, without repeated words.")
                words = narration_size(beats)
                if short and await same_story(ask, previous[chapters:], " ".join(b.line for b in beats)):
                    raise ValueError("The two shorts must have different answers.")
                if short and not 42 <= words <= 130:
                    raise ValueError("Each short must be about 80 words.")
                if (not p or short) and "?" not in beats[0].line:
                    raise ValueError("Open each video with one short question.")
                line_check(beats, pages, " ".join(previous), words)
                previous.append(" ".join(b.line for b in beats))
                output.append(timed)
            size = sum(len(t.split()) for t in previous[:chapters])
            if not cfg.minutes * 99 <= size <= cfg.minutes * 184:
                raise ValueError(
                    f"That was {size} words. Aim for {cfg.minutes * 145} in the main reading alone."
                )
            break
        except (ValueError, ProviderError) as exc:
            feedback = str(exc)[:280]
            await save("revision", take_feedback=feedback, take_attempt=attempt + 1)
    else:
        return None
    parts = []
    for p, timed in enumerate(output):
        short = p >= chapters
        focus = previous[p][:260]
        shots = await direct(
            ask,
            [b for b, _ in timed],
            dict(
                focus=focus,
                assignment=subject,
                editorial_brief=cfg.remit,
                format="vertical short" if short else f"chapter {p + 1} of {chapters}",
                pages=pages,
                prior_shots=[b["shot"] for prior in parts for b in prior["beats"]][-10:],
            ),
            passages=[refs for _, refs in timed],
        )
        title = (
            shots[0]["line"].split("?")[0][:73] + "?" if short else pitch["chapters"][p].split(":")[0][:70]
        )
        parts.append(
            dict(title=headings[p] or title, beats=shots, vertical=short, visual_edit=1, corrections=0)
        )
    return parts
