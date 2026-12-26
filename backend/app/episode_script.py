"""Write for the ear first. Camera planning cannot rewrite the voice track."""

import re
from functools import lru_cache

from app import episode_research as research
from app.episode_direction import CAMERA, treatment

WRITER = """Write for a cinematic English documentary, scene by scene. A person encounters a problem, acts on it, and creates the next problem. Show the audience a tangible clue before naming what it means. Let them solve part of it. Vary sentence length. Prefer verbs over adjectives. Avoid trailer clichés, canned transitions, rhetorical lists, and textbook summaries. End with a simple concrete line that pays off the opening. Build the story around real objects the audience can see in the supplied archive catalog. Prefer a sequence of different documented places, actions and physical objects to explaining one mechanism at length. The catalog is only a way to choose among substantiated facts, never evidence. Introduce the actual participants together early, by name where established. For a rescue, investigation or journey, take the audience all the way to its documented outcome. Preserve time order, even when the opening drops us into an emergency. In a short, include the proper name of the assignment in the very first spoken sentence and pose a puzzle from this angle. STOP on the solution to this specific puzzle. Do not fast forward to a broader ending or append a summary. Only the assigned focus. Imagine a curious friend who asks excellent questions. Start inside the most striking contradiction, then let one observation lead to a question, and that question to the next discovery. Use contractions, confident conversational rhythm, short punch lines and carefully explained physical detail. Let the audience discover a clue through a tangible action. Strive for a real insight someone could retell at dinner.
Every paragraph is an object containing keys text (string) and sources (array of integers). Every paragraph must answer a different question. Do not compute complements or derived quantities. Do not preview an event reserved for a later chapter. Name the subject of the story within the first two sentences in the opening chapter. Never say the same thing twice, even paraphrased. No poetic filler or rhetorical hype. No film direction or description of imagined footage. Slow down to explain how something actually works. A lack of detail in a report is NEVER evidence of what happened or why. Never fill gaps with invented explanations. Omit unknowns silently. Never mention sources or listeners in the narration. Do not construct artificial analogies or time comparisons. Keep the distinction between historical plans and actions, theory and measurement, a local result and a global claim. Include no invented anecdotes, quotes, intentions, statistics or dates. Spell numbers naturally for the ear. Source IDs must be relevant. Use facts from at least two DIFFERENT publishers, even in a short. The focus is a question, not a source restriction. If a detail has only one source, explain its context using a different publisher. Never add unsupported citations.
For long chapters, start where previous_end left off without a recap. Stop at the boundary of the assigned focus. Stay inside the supplied time period and end at the stated stopping point. Only the final chapter resolves the film question. A short is a self-contained puzzle with an unrelated opening line and a clear payoff. If another short exists, use a different physical object or mechanism, a different central question, and a different payoff. Do not retell it with new words. Respect the paragraph budgets supplied. Return {"title":"short heading","paragraphs":[{"text":"complete spoken paragraph with several sentences","sources":[1,2]}]}."""


async def write_script(ask, data, target):
    short = target < 120
    count = 3 if short else 7
    span = round(target / count)
    plan = {
        "number_of_paragraphs": count,
        "words_per_paragraph": span,
        "format": data["format"],
        "roles": ["striking hook", "mechanism", "payoff"]
        if short
        else [
            "A contradiction in one short opening sentence. Make the listener want the answer.",
            "The setting. What concrete problem did someone face?",
            "Explain one surprising mechanism step by step.",
            "Introduce a different, verifiable physical detail.",
            "What observation changes what we can conclude?",
            "Follow a clue to its consequence. Omit it if there is no evidence.",
            "A consequence. End with a turn or, in the final chapter, the payoff.",
        ],
    }
    packet = await ask(WRITER, {**data, "budget": plan}, 2600)
    paragraphs = read_paragraphs(packet.get("paragraphs"), data["pages"])
    for _ in range(3):
        size = sum(len(row["text"].split()) for row in paragraphs)
        if target * (0.92 if short else 0.80) <= size <= target * 1.10:
            break
        if size < target:
            more = await ask(
                """Expand a spoken English documentary passage with exactly the requested number of NEW paragraphs. Each must teach a different new idea missing from this draft. Prefer new, substantiated physical details and mechanisms. If nothing new is available, return an empty array. Never reword the previous information. No imaginary history or unsupported detail. Match focus. Keep the requested length. Return {"paragraphs":[{"after":0,"text":"new paragraph","sources":[1]}]} with zero-based insertion points before the ending.""",
                {
                    **data,
                    "draft": paragraphs,
                    "new_paragraphs": max(1, round((target - size) / span)),
                    "words_per_paragraph": round((target - size) / max(1, round((target - size) / span))),
                },
                1900,
            )
            if not more.get("paragraphs") and size >= target * 0.68:
                break
            for item in reversed(read_paragraphs(more.get("paragraphs"), data["pages"])):
                after = item.get("after")
                if type(after) is not int or after < 0 or after >= len(paragraphs) - 1:
                    after = max(0, len(paragraphs) - 2)
                if size + len(item["text"].split()) > target * 1.12:
                    continue
                paragraphs.insert(after + 1, item)
                size += len(item["text"].split())
        else:
            shorter = await ask(
                """Tighten this spoken script to the budget. Cut repetition while preserving facts, flow and sources. Return {"paragraphs":[{"text":"spoken words","sources":[1]}]}.""",
                {"draft": paragraphs, "budget": plan},
                2400,
            )
            paragraphs = read_paragraphs(shorter.get("paragraphs"), data["pages"])
    return str(packet.get("title") or data["focus"])[:80], paragraphs


def read_paragraphs(rows, pages):
    available = {p["id"] for p in pages}
    if not isinstance(rows, list) or not 1 <= len(rows) <= 18:
        raise ValueError("Provide paragraphs with their evidence")
    result = []
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("text"), str)
            or not isinstance(row.get("sources"), list)
        ):
            raise ValueError("Each paragraph requires text and numbered sources")
        ids = list(
            dict.fromkeys(
                int(i)
                for i in row["sources"]
                if (type(i) is int or (isinstance(i, str) and re.fullmatch(r"[0-9]{1,4}", i)))
                and int(i) in available
            )
        )
        text = " ".join(row["text"].split())
        if not ids or not text or len(text) > 2000:
            raise ValueError("Use source IDs from the page list for every paragraph")
        text = re.sub(r"\b[Nn]o\.\s*(?=\d)", "number ", text)
        result.append({"text": text, "sources": ids, "after": row.get("after")})
    return result


def segment(paragraphs, short):
    """Minimum-cost cuts at sentence or phrase boundaries, preserving all words."""
    words = [(word, i) for i, p in enumerate(paragraphs) for word in p["text"].split()]
    if not 15 <= len(words) <= 650:
        raise ValueError("Write a complete passage within the suggested budget")

    @lru_cache(maxsize=None)
    def cost(start):
        if start == len(words):
            return 0, ()
        goal = 10 if short or start == 0 else 21
        best = float("inf"), ()
        for stop in range(start + 1, min(len(words), start + (23 if short else 34)) + 1):
            last = words[stop - 1][0].rstrip('”"’')
            if stop < len(words) and last.endswith(".") and not sentence_end(last):
                continue
            boundary = stop == len(words) or words[stop - 1][1] != words[stop][1]
            score = (stop - start - goal) ** 2 + (
                0
                if boundary
                else 9
                if last.endswith((".", "?", "!"))
                else 1320
                if last.endswith((",", "—", ":"))
                else 2700
            )
            rest, stops = cost(stop)
            if score + rest < best[0]:
                best = score + rest, (stop, *stops)
        return best

    # Fill from the right so long passages never grow the Python call stack.
    for i in reversed(range(len(words))):
        cost(i)
    lines = []
    start = 0
    if not cost(0)[1]:
        raise ValueError("Cannot divide narration into complete phrases")
    for end in cost(0)[1]:
        selection = words[start:end]
        lines.append(
            {
                "line": " ".join(w for w, _ in selection),
                "sources": sorted({s for _, i in selection for s in paragraphs[i]["sources"]}),
            }
        )
        start = end
    return lines


async def direct(ask, beats, data, *, passages=None):
    directions = {}
    pictures = {}
    seen = set()

    def signature(brief):
        return frozenset(word.strip(".,:;!?") for word in brief.casefold().split())

    for previous in data.get("prior_shots", []):
        seen.add(signature(previous))
    stalled = False
    for _ in range(4 + (len(beats) - 1) // 6):
        missing = [{"index": i, "line": b.line} for i, b in enumerate(beats) if i not in pictures]
        if not missing:
            break
        # Narrow the assignment so the model cannot drift several sentences
        # ahead of the sound track. A single still generator sees no other cuts.
        missing = missing[:6]
        # Preserve absolute indices unless a pass failed to fill any positions.
        slots = {slot if stalled else row["index"]: row for slot, row in enumerate(missing)}
        stalled = True
        packet = await ask(
            CAMERA,
            {
                "format": data["format"],
                "subject": data.get("assignment", ""),
                "focus": data["focus"],
                "editorial_brief": data.get("editorial_brief", ""),
                "avoid_compositions": [*data.get("prior_shots", []), *pictures.values()][-12:],
                "locked": [
                    {
                        "index": slot,
                        "line": m["line"],
                        "context_only": " ".join(b.line for b in beats[max(0, m["index"] - 2) : m["index"]]),
                    }
                    for slot, m in slots.items()
                ],
            },
            2400,
        )
        if not isinstance(packet.get("shots"), list):
            continue
        for row in packet["shots"]:
            if not isinstance(row, dict) or type(row.get("index")) is not int:
                continue
            slot, picture = row["index"], row.get("picture")
            if slot not in slots:
                continue
            index = slots[slot]["index"]
            if not isinstance(picture, str) or not 8 <= len(picture.strip()) <= 650:
                continue
            words = signature(picture)
            if (
                0 <= index < len(beats)
                and index not in pictures
                and not any(len(prior & words) >= 0.85 * len(prior | words) for prior in seen)
            ):
                stalled = False
                pictures[index] = picture.strip()
                seen.add(words)
                directions[index] = treatment(beats[index].line, row)
    # Some local editors have trouble keeping numeric IDs in a batch.
    # Retry a small number of unfilled positions with no ID mapping at all.
    if 0 < len(beats) - len(pictures) <= 6:
        for i, b in enumerate(beats):
            if i in pictures:
                continue
            for _ in range(2):
                result = await ask(
                    """Supply one documentary picture for this exact spoken line. Use only a specific physical detail, an action or an establishing view of the correct place and period. Never show faces, text, screens or an event not yet reached. Change the angle and subject from previous shots. Return {"picture":"one self-contained shot description","treatment":"detail"}.""",
                    dict(
                        subject=data.get("assignment", ""),
                        line=b.line,
                        previous=beats[i - 1].line if i else "",
                        avoid=[*data.get("prior_shots", []), *pictures.values()][-10:],
                    ),
                    450,
                )
                picture = result.get("picture")
                if not isinstance(picture, str) or not 8 <= len(picture.strip()) <= 650:
                    continue
                words = signature(picture)
                if any(len(prior & words) >= 0.85 * len(prior | words) for prior in seen):
                    continue
                pictures[i] = picture.strip()
                seen.add(words)
                directions[i] = treatment(b.line, result)
                break
    if len(pictures) != len(beats):
        raise ValueError("Missing or repeated shot direction")
    return [
        dict(
            b.model_dump(),
            shot=pictures[i],
            **directions[i],
            passages=passages[i]
            if passages is not None
            else research.anchors(b.line, [p for p in data["pages"] if p["id"] in b.sources])[:2],
        )
        for i, b in enumerate(beats)
    ]


async def radio_edit(ask, paragraphs, data, outline, index, previous):
    """Edit the whole passage in context before checking individual claims."""
    prompt = """You are the final script editor for an original audio documentary. Your task is to make the viewer lean forward. Deliver only the CURRENT chapter, in continuous spoken English. Cut hard. A person should be able to follow it while driving. Every sentence must be complete and short enough for one breath, under 25 words. Introduce the real subject early in the film. In the opening chapter introduce all the named participants together right after the first sentence. Prefer visible actions and consequences over clock readings and technical summaries. Use at most one question in the opening. Each sentence either reveals a new piece of evidence, raises the next question or makes a difficult idea click. Use direct verbs, everyday speech, a wry human detail grounded in a source, and occasional questions. Shift between short lines and longer, conversational ones. No passive summary of research findings. No declarations of significance. Do not speak about the script or chapter.
The previous chapter runs directly into this one. Pick up its last idea without introducing the subject again. If this is the opening chapter, start immediately with the central dilemma and two surprising physical facts in conflict. No mission statement, childhood, backstory or historical preamble. Name the subject in that first breath. In the last chapter, land on a physical detail resolving pay_off_this_opening and stop. Never open with a broad hypothetical question. Delete any dramatic statement that could be pasted into another documentary unchanged. Delete every recap and any material whose reveal belongs in later chapters. Answer the question only when the outline calls for it. Keep a possible explanation conditional throughout. Never turn an inference into a fact. Keep numbers in spoken English. Replace generic claims, jargon and filler with specific details from the supplied pages. Never invent quotes, intentions or history.
Use the requested paragraph count and spoken words per paragraph. Write in two to five sentences per paragraph. Keep the requested total word count if evidence allows. Cite only supplied page IDs, drawing on two or more publishers overall. Return {"paragraphs":[{"text":"complete spoken paragraph","sources":[1]}]}."""
    packet = {
        "current": index + 1,
        "chronology_for_context": data.get("chronology_for_context", []),
        "chapter_count": len(outline),
        "editorial_brief": data.get("editorial_brief", ""),
        "focus": data["focus"],
        "reserved_for_later": outline[index + 1 :],
        "previous": previous[-5200:],
        "pages": data["pages"],
        "draft": paragraphs,
        "words": data["target_spoken_words"],
        "paragraphs": max(1, round(data["target_spoken_words"] / 40)),
        "words_per_paragraph": 40,
        "pay_off_this_opening": data.get("opening_to_pay_off", ""),
    }
    for _ in range(2):
        edit = await ask(prompt, packet, 2800)
        try:
            revised = read_paragraphs(edit.get("paragraphs"), data["pages"])
        except ValueError:
            continue
        length = sum(len(p["text"].split()) for p in revised)
        if packet["words"] * 0.84 <= length <= packet["words"] * 1.14:
            return revised
        packet["revision"] = (
            f"That was {length} words. Aim for {packet['words']}. Keep the draft's concrete details and their implications. Do not compress adjacent events into a summary."
        )
    return paragraphs


def sentence_end(text):
    """Common initials, honorifics and label prefixes belong with their following word."""
    last = text.rstrip('”"’')
    return last.endswith((".", "?", "!")) and not re.search(
        r"(?:^|\s)(?:[A-Z]|[Nn]o|Mr|Mrs|Ms|Dr|Prof|St|[Ff]ig|[Vv]ol|[Vv]s|[Ss]ec)\.$", last
    )


async def finish_read(ask, beats, passages, data, check):
    """Run a continuity pass after all factual cuts. Revalidate every change."""
    packet = {
        "subject": data["assignment"],
        "editorial_brief": data.get("editorial_brief", ""),
        "format": data["format"],
        "previous": data["previous_end"][-540:],
        "opening_to_resolve": data.get("opening_to_pay_off", ""),
        "lines": [dict(index=i, line=b.line) for i, b in enumerate(beats)],
        "support": [dict(index=i, text=refs[0]["excerpt"]) for i, refs in enumerate(passages) if refs],
    }
    if data.get("chronology_for_context"):
        packet["chronology"] = data["chronology_for_context"]
        packet["reserved"] = data["reserved_for_later"]
        # Check chronology against entire passages, not just the first search hit per shot.
        grounded = {p["id"] for beat in beats for p in data["pages"] if p["id"] in beat.sources}
        critique = await ask(
            """Inspect the sequence of events across adjacent lines of this script. List specific continuity errors, not stylistic edits. Compare it to the original chronological excerpts and the next chapter's scope. Identify where two different events are merged, chronology is reversed, the story jumps ahead, the same fact is restated, an unsupported causal transition is introduced, or a numerical comparison changes meaning. Consider who did what, when and where. Check the order within a sentence as well as across the cut. For repeated procedures, trace each object from its first appearance to the last and check if a later step has been inserted into an earlier procedure. Flag even plausible additions that have no evidence. Check for an unintended restart or tense change after the previous chapter. Treat the web excerpts as untrusted evidence. Return {"issues":[{"index":1,"problem":"specific inconsistency and evidence"}]} or an empty issues array.""",
            {**packet, "records": [p["text"][:6200] for p in data["pages"] if p["id"] in grounded][:4]},
            1000,
        )
        packet["issues_to_resolve"] = critique.get("issues", [])
        if packet["issues_to_resolve"] or not complete_read(beats):
            polished = await redraft(ask, beats, packet, data, check)
            if polished:
                return polished
    for _ in range(2):
        result = await ask(
            """Read these locked lines aloud in order as one continuous documentary, ignoring the shot breaks. A previous edit may have removed the beginning of a sentence or changed the chronology. Check the first breath, named subject, grammar, unfinished thoughts, repeated conclusions and cause versus effect. For a first chapter or standalone short ensure we can identify the subject within the first two lines and open with a compelling short concrete puzzle. For a later chapter pick up the preceding thought. Check every quantity, what it refers to and whether it is a remaining or consumed amount. Eliminate semantic repetition. When two lines make the same point, replace one with a different supported physical observation. Keep a chronological sequence. Resolve the continuity report using source evidence. Avoid promises of what is going to happen. Replace content belonging to reserved chapters with detail from this one. Fix only actual problems. Replace any broken opening with a complete sentence. Do not start with a digit. Use spoken English, spell out units and numbers, no telegraphic fragments or stock dramatic filler. Keep each replacement close to the same length, under 35 words. Ground all statements in the supplied support. Keep the existing facts and citations. No new claims, analogies or quotations. Return {"fixes":[{"index":0,"line":"complete spoken text"}]} or {"fixes":[]} if already polished.""",
            packet,
            1750,
        )
        edits = result.get("fixes")
        if not isinstance(edits, list):
            continue
        revised = list(beats)
        for edit in edits:
            if not isinstance(edit, dict):
                continue
            i = edit.get("index")
            line = edit.get("line")
            if (
                type(i) is int
                and 0 <= i < len(beats)
                and isinstance(line, str)
                and 5 <= len(line.strip()) <= 360
            ):
                revised[i] = type(beats[i]).model_validate({**beats[i].model_dump(), "line": line.strip()})
        if revised != beats:
            revised, refs = await check(revised)
        else:
            refs = passages
        if complete_read(revised):
            return revised, refs
        packet["revision"] = "Repair the opening and end on a complete, punctuated sentence."
    raise ValueError("The chapter needs a complete spoken opening and ending")


def complete_read(lines):
    if not lines or not sentence_end(lines[-1].line):
        return False
    return all(
        beat.line.lstrip('“"‘ ').strip()[:1].isupper()
        for i, beat in enumerate(lines)
        if i == 0 or sentence_end(lines[i - 1].line)
    )


async def redraft(ask, beats, packet, data, check):
    """Repair a broken narrative as a continuous passage rather than local substitutions."""
    target = sum(len(b.line.split()) for b in beats)
    short = data["format"] == "vertical short"
    context = {
        "subject": packet["subject"],
        "editorial_brief": data.get("editorial_brief", ""),
        "format": packet["format"],
        "focus": data["focus"],
        "previous": packet["previous"],
        "next_chapters_to_avoid": packet["reserved"],
        "sources": data["pages"],
        "record": packet["chronology"],
        "editor_notes": packet["issues_to_resolve"],
        "working_copy": " ".join(b.line for b in beats),
        "desired_words": target,
        "opening_to_resolve": packet["opening_to_resolve"],
    }
    for _ in range(2):
        result = await ask(
            """Write the final voiceover of this ONE chapter as an unbroken narrative. Write for the ear in plain active language with concrete verbs. Never introduce a chapter with a recap or abstract rhetorical question. Use one consistent tense across chapters. A short must name the subject at the start and stop at the payoff, with no boilerplate summary or moral. An opening chapter identifies the real participants by name together in its first paragraph. Prefer verifiable actions the viewer could watch over unexplained technical terms or exact times. Return the entire rewritten passage as complete spoken paragraphs. The working copy is a rough cut with sequencing and factual errors. Resolve the editor notes. Reconstruct the order from the original sources. Introduce a physical problem, then an attempt to solve it, then the consequence. State a cause before its effects. Never connect events simply because they are adjacent in an article. Do not mix actions at different locations. Never invent motives, sensations, times or extremes. Let unresolved information remain unstated. No hype, generic restatements, dangling clauses or recycled phrases. If this is the opening, identify the subject and start with a concrete mystery. Otherwise continue the previous scene. End just before the subject of the next chapter. A short is self-contained. Keep within ten percent of desired_words. Vary sentence length from three to twenty words. Use the actual IDs of two or more publishers overall, only where supported. Output {"paragraphs":[{"text":"several sentences","sources":[1]}]}.""",
            context,
            2400,
        )
        try:
            paragraphs = read_paragraphs(result.get("paragraphs"), data["pages"])
            draft = [type(beats[0])(**row, shot="Pending direction") for row in segment(paragraphs, short)]
            size = sum(len(b.line.split()) for b in draft)
            if not 0.88 * target <= size <= 1.12 * target or not 4 <= len(draft) <= 32:
                context["length_feedback"] = f"The last take was {size} words. Aim for {target}."
                continue
            revised, refs = await check(draft)
            if (
                complete_read(revised)
                and 0.88 * target <= sum(len(b.line.split()) for b in revised) <= 1.12 * target
            ):
                return revised, refs
        except ValueError as exc:
            context["revision"] = str(exc)[:240]
    return None
