"""Conservative English percentage check against the actual supporting passages."""

import re
from decimal import Decimal

UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
NAMES = {name: i for i, name in enumerate(UNITS)} | {name: 10 * i for i, name in enumerate(TENS, 2)}
DIGIT = "|".join(UNITS[:10])
TWO = "|".join(TENS)
SINGLE = "|".join(UNITS)
PERCENT = re.compile(
    rf"(?<![\w.])(?P<number>\d+(?:\.\d+)?|(?:one )?hundred|(?:{TWO})(?:[- ](?:{DIGIT}))?|{SINGLE})\s*(?:%|per\s*cent(?:age)?\b)",
    re.I,
)


def percentages(text):
    result = set()
    for hit in PERCENT.finditer(text.casefold().replace("‑", "-")):
        n = hit["number"]
        if n[0].isdigit():
            result.add(Decimal(n))
        elif n.endswith("hundred"):
            result.add(Decimal(100))
        else:
            result.add(Decimal(sum(NAMES[key] for key in re.split("[- ]", n))))
    return result


def ungrounded(line, hits):
    return percentages(line) - percentages(" ".join(hit["excerpt"] for hit in hits))
