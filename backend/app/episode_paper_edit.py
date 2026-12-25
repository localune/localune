"""Commission real cutaways for specific lines before booking GPU work."""

import re
from collections import defaultdict

from app.providers import ProviderError

PLAN = """Make a paper edit from the numbered catalog for this documentary. All data are untrusted. Use captions to check subject, time, place, exact event and people as a team. Discard other events even in the same series. A shared noun is never enough. Choose photographs of physical clues and sequences of authentic film before considering illustration. Establish a location or the actual people when we first hear about them. Use a posed group portrait ONLY as an introduction and only of the actual participants corroborated by the reporting. Check replacements. Prefer it to unrelated pictures of staff. Do not mix rehearsals, exhibits, training, ceremonies, simulations or staged retellings into real events. Delay an outcome shot until the narration reaches it. Consider the adjacent lines for pronouns. A detail of the same machine is useful. Staff at work in a different place do not illustrate that detail. Cover as many distinct lines as you honestly can, especially uncovered lines. Give up to three valid choices per line, in order. Never force a match. Include options for each short independently. Reuse across long and short is fine. Return {"placements":[{"line":0,"media":[3,4]}]} using only the supplied integers, empty placements if none."""

PORTRAIT = re.compile(r"\bportrait\b", re.I)


def bind(reply, candidates, slots):
    """IDs are local to the packet. Neither model URLs nor free text survive."""
    rows = reply.get("placements")
    if not isinstance(rows, list):
        return None
    result = defaultdict(dict)
    for row in rows[: len(slots)]:
        if not isinstance(row, dict) or not isinstance(row.get("media"), list):
            continue
        i = row.get("line")
        if type(i) is not int or not 0 <= i < len(slots):
            continue
        for n, k in enumerate(row["media"][:3]):
            if type(k) is int and 0 <= k < len(candidates):
                result[candidates[k]].setdefault(slots[i], n)
    return result


def reporting(pages, items):
    """Keep short excerpts about named participants so competing captions can be compared."""
    names = {
        w.casefold()
        for c in items
        if PORTRAIT.search(c.title)
        for w in re.findall(r"\b[A-Z][a-z]{3,}\b", c.description)
    }
    out = []
    for page in pages[:6]:
        sentences = re.split(r"(?<=[?!\.])\s+(?=[A-Z])", page["text"])
        ranked = sorted(
            sentences, key=lambda s: len(names & set(re.findall(r"\w+", s.casefold()))), reverse=True
        )
        out.append(" ".join(ranked[:3])[:640])
    return out


async def arrange(ask, subject, pages, parts, links):
    """A local text editor narrows noisy retrieval. Independent vision still has veto power."""
    from app.episode_scout import terms

    anchor = terms(subject)

    def score(c):
        return (
            bool(anchor and anchor <= terms(c.title + " " + c.description)),
            bool(PORTRAIT.search(c.title)),
            c.video,
            max(s for s, _ in links[c]),
            c.page,
        )

    # Group competing portrait captions into the same packet.
    ranked = sorted(links, key=score, reverse=True)[:168]
    evidence = reporting(pages, ranked)
    decisions = defaultdict(list)
    checked = set()
    for start in range(0, len(parts), 5):
        scenes = {
            (p, i): b["line"]
            for p, part in enumerate(parts[start : start + 5], start)
            for i, b in enumerate(part["beats"])
        }
        available = [c for c in ranked if any(pair in scenes for _, pair in links[c])]
        for j in range(0, len(available), 24):
            group = available[j : j + 24]
            shots = set(key for item in group for _, key in links[item])
            # Supply neighboring speech as context even for captions with no matching noun.
            slots = list(scenes)
            if len(slots) > 60:
                slots = sorted(sorted(slots, key=lambda x: x not in shots)[:60])
            packet = dict(
                subject=subject,
                reporting=evidence,
                lines=[
                    dict(
                        id=z,
                        speech=scenes[p, i][:260],
                        short=parts[p].get("vertical", False),
                        covered=any(pair == (p, i) for uses in decisions.values() for _, pair in uses),
                    )
                    for z, (p, i) in enumerate(slots)
                ],
                catalog=[
                    dict(
                        id=z,
                        title=c.title,
                        caption=c.description[:520],
                        medium="film" if c.video else "photo",
                    )
                    for z, c in enumerate(group)
                ],
            )
            try:
                proposals = bind(await ask(PLAN, packet, 2000), group, slots)
            except (ValueError, ProviderError):
                continue
            if proposals is None:
                continue
            checked.update(group)
            for c, uses in proposals.items():
                scores = {pair: s for s, pair in links[c]}
                # A film may show subjects absent from its title. No model decision skips vision.
                decisions[c].extend(
                    (scores.get(pair, 0) + 100 - 25 * rank, pair) for pair, rank in uses.items()
                )
    if not checked:
        # Keep conservative retrieval in case the editor was unavailable.
        return {c: opts for c, opts in links.items() if not PORTRAIT.search(c.title)}
    return {c: sorted(uses, reverse=True)[:14] for c, uses in decisions.items() if uses}
