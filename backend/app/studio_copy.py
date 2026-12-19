"""Check newly authored copy against the actual host names chosen for this turn."""

import re
from urllib.parse import urlsplit

from app.studio_schema import Storyboard, validate_narration_words

HOST = re.compile(r"(?<![\w@.-])(?:[^\W_][\w-]{0,62}\.)+[^\W\d_]{2,63}(?![\w-])")


def selected_names(research):
    names = {}
    for page in research or []:
        source = urlsplit(page["url"])
        if source.scheme in {"http", "https"} and source.hostname and not source.username:
            display = source.netloc.split(":")[0]
            if HOST.fullmatch(display):
                names[source.hostname.casefold()] = display
    return names


def near_label(a, b):
    # One insertion, deletion or substitution in the name, never a new suffix.
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    for i, c in enumerate(a):
        if c != b[i]:
            return a[i + int(len(a) == len(b)) :] == b[i + 1 :]
    return True


def ground_names(plan, options, names, brief):
    if not names:
        return plan
    known = {m.group().casefold() for m in HOST.finditer(brief)}

    def correct(match):
        value = match.group()
        key = value.casefold()
        if key in names or key in known:
            return value
        label, tail = key.split(".", 1)
        matches = [
            original
            for host, original in names.items()
            if host.split(".", 1)[1] == tail and near_label(label, host.split(".", 1)[0])
        ]
        return matches[0] if len(matches) == 1 else value

    values = plan.model_dump(mode="json")
    for shot in values["scenes"]:
        for key in ("title", "eyebrow", "body", "narration"):
            before = shot[key]
            shot[key] = HOST.sub(correct, before)
            if key == "narration" and before != shot[key]:
                shot.pop("narration_segments", None)
        shot["points"] = [HOST.sub(correct, p) for p in shot["points"]]
    result = Storyboard.model_validate(values)
    validate_narration_words(result, options)
    return result
