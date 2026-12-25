"""Editorial instructions are descriptive. No generated code, links or paths."""

import re

CAMERA = """Direct a documentary sequence for the locked voice track. Each numbered line has its OWN independent image generator. It sees ONLY your picture field, no previous shot. Depict only the spoken event at the matching index. Never illustrate a later event early. Resolve every pronoun and ambiguous term in the context of the historical subject, exact year, place and setting. Explicitly repeat that setting inside EVERY picture. Name the type of vehicle, location and period in plain visual terms, not just proper names. For a reconstruction, show what the participants saw or touched. Leave human likenesses entirely to original archival material. Use a first-person viewpoint, physical objects in action, tools or gloved hands. No invented faces, substitute actors, teams or portraits. Choose one physically filmable shot, no montage, storyboard, split screen, cut, written diagram or collage within a picture. Compose for clear exposure, separation of subject and background and readable midtones. Make the viewer see what happened, where and how. Show the real named machine, landscape, event, subject or object at the time and place mentioned. Avoid abstract substitutes, generic labs and repeated props. Establish place and scale before details. When explaining a mechanism show it in operation. Change viewpoint, distance, location and physical action between shots. Start a vertical story with its payoff in motion. Do not reuse the film's compositions. Respect the shared palette and lighting, without adding a brand-colored object. Keep people anonymous. No text or captions inside the imagery.
For each index describe one specific cinematic picture including the subject, environment and an observable action completed in a few seconds. Also choose a treatment from action (something moves or changes), scene (establishing shot), detail (a revealing close-up), sequence (trace two or three steps), contrast (compare two things), emphasis (a key number or term). Vary the treatment. Include at least one action in each group of five. For graphic treatments select short consecutive phrases quoted EXACTLY from that line, in speaking order, each one to four words. Do not invent text or imply causality. Return {"shots":[{"index":0,"picture":"visual direction","treatment":"sequence","phrases":["first phrase","second phrase"]}]}."""


def terms(text):
    return re.findall(r"[\w'’-]+", text.casefold())


def treatment(line, row):
    """Titles are extractive, checked against this particular spoken line."""
    words = re.findall(r"[\w'’-]+", line)
    lower = [w.casefold() for w in words]
    selected = []
    offset = 0
    phrases = row.get("phrases")
    for phrase in phrases[:12] if isinstance(phrases, list) else []:
        if len(selected) == 3:
            break
        tokens = terms(phrase) if isinstance(phrase, str) else []
        if not 1 <= len(tokens) <= 4 or len(" ".join(tokens)) > 32:
            continue
        for i in range(offset, len(words)):
            if lower[i : i + len(tokens)] == tokens:
                offset = i + len(tokens)
                selected.append(" ".join(words[i:offset]))
                break
    mode = row.get("treatment")
    if mode not in ("action", "scene", "detail", "sequence", "contrast", "emphasis"):
        mode = "scene"
    if mode in ("sequence", "contrast") and len(selected) < 2:
        mode = "detail"
    if not selected and words:
        # Keep a concrete term available if the model omitted a callout.
        selected = [max(words, key=lambda w: (any(c.isdigit() for c in w), len(w)))[:32]]
    return {"treatment": mode, "phrases": selected}


def moving_indices(beats, short, reserved=(), *, fill_gaps=False):
    """Spread scarce motion budget across events, preferring short executable actions."""
    limit = min(3, max(1, (len(beats) + 5) // 7)) if not short else min(2, 1 + int(len(beats) >= 7))
    chosen = set()
    for block in range(limit):
        window = range(block * len(beats) // limit, (block + 1) * len(beats) // limit)
        eligible = [
            i
            for i in window
            if i not in reserved
            and len(beats[i]["line"].split()) <= (17 if short else 22)
            and all(abs(i - j) > 1 for j in chosen)
        ]
        if eligible:

            def priority(i):
                beat = beats[i]
                return (
                    beat.get("treatment") == "action",
                    i == 0,
                    beat.get("treatment") == "scene",
                    -len(beat["line"].split()),
                )

            chosen.add(max(eligible, key=priority))
    if fill_gaps:
        # Keep the strongest directed actions, then fill the largest motion gaps.
        limit = min(3 if short else 5, (len(beats) + 2) // (3 if short else 4))
        while len(chosen) < limit:
            gaps = [
                (min((abs(i - j) for j in chosen), default=len(beats)), beat.get("treatment") == "action", -i)
                for i, beat in enumerate(beats)
                if i not in reserved and len(beat["line"].split()) <= (17 if short else 22)
            ]
            if not gaps or max(gaps)[0] < 2:
                break
            chosen.add(-max(gaps)[2])
    return chosen


def supports_motion(profile, short):
    if not profile.get("available"):
        return False
    recipe = profile.get("operation_recipe") or {}
    if recipe.get("image_required"):
        return False
    if not short:
        return True
    if recipe:
        return recipe.get("height", 0) > recipe.get("width", 0)
    from app.video import bounded_video_resolutions
    from app.video_schema import BOUNDED_VIDEO_PORTRAIT

    return BOUNDED_VIDEO_PORTRAIT in bounded_video_resolutions(profile)
