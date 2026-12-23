"""Phrase cards follow the speech stem. No transcription of the mixed music."""

import re
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.artifacts import open_artifact_file
from app.paths import safe_join

FACES = Path(__file__).parent / "typefaces"
WHITE = "#fffdf3"
DARK = "#101016"
YELLOW = "#ffdd34"


@lru_cache(maxsize=80)
def font(size, heavy=True):
    weight = "ExtraBold" if heavy else "Medium"
    return ImageFont.truetype(str(FACES / f"BarlowSemiCondensed-{weight}.ttf"), max(1, size))


def envelope(root, voice):
    """10 ms levels, before the music bed. The caller has verified the frozen binding."""
    relative = voice["relative_path"]
    path = safe_join(root, relative)
    if path != root / relative or not relative.startswith("artifacts/"):
        raise ValueError("Invalid voice source")
    with open_artifact_file(path) as stream, wave.open(stream, "rb") as wav:
        rate = wav.getframerate()
        if (
            wav.getsampwidth() != 2
            or rate != voice["sample_rate"]
            or wav.getnchannels() not in (1, 2)
            or wav.getnframes() != voice["samples"]
            or wav.getnframes() > 90 * rate
        ):
            raise ValueError("Unexpected voice format")
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").reshape(-1, wav.getnchannels())
    if len(pcm) != voice["samples"]:
        raise ValueError("Incomplete voice cue")
    power = np.mean(pcm.astype(np.float32) ** 2, axis=1)
    starts = np.arange(0, len(pcm), max(1, round(rate / 100)))
    return np.sqrt(np.add.reduceat(power, starts) / np.diff(np.r_[starts, len(pcm)]))


def speech_ticks(text, levels, lead, frames):
    """Estimate word boundaries on a speech clock that slows down during pauses."""
    words = text.split()
    if not words or frames < len(words) or not len(levels):
        raise ValueError("Missing or unusable caption timing")
    loud = max(1, float(np.percentile(levels, 90)))
    active = np.flatnonzero(levels > max(25, loud * 0.065))
    if not active.size:
        raise ValueError("Cannot place subtitles on silent narration")
    left, right = active[0], active[-1] + 1
    energy = np.convolve(np.clip(levels / loud, 0, 1), [0.25, 0.5, 0.25], mode="same")
    clock = np.cumsum(np.clip(energy[left:right] * 7, 0.055, 1))

    # Vowel groups approximate spoken length more closely than characters alone.
    def weight(word):
        return 1.2 + min(12, len(word)) * 0.3 + len(re.findall("[aeiouy]+", word.casefold())) * 0.8

    costs = np.cumsum([weight(w) for w in words])

    def frame(t):
        return int(round(lead + t * 0.3))

    ticks = [max(0, min(frames - len(words), frame(left) - 1))]
    for n, goal in enumerate(costs[:-1], 1):
        center = left + int(np.searchsorted(clock, clock[-1] * goal / costs[-1]))
        radius = 23 if words[n - 1].endswith((",", ".", "!", "?")) else 11
        candidates = range(max(left, center - radius), min(right, center + radius + 1))
        boundary = min(candidates, key=lambda t: energy[t] + 0.39 * ((t - center) / radius) ** 2)
        ticks.append(min(frames - len(words) + n, max(ticks[-1] + 1, frame(boundary))))
    ticks.append(min(frames, max(ticks[-1] + 1, frame(right) + 4)))
    return ticks


def caption_groups(text, ticks):
    """Choose one or two compact lines. Don't orphan a short final word."""
    words = text.split()
    if len(ticks) != len(words) + 1 or any(b <= a for a, b in zip(ticks, ticks[1:])):
        raise ValueError("Bad word clock")
    out = []
    start = 0
    while start < len(words):
        stop = start + 1
        while stop < len(words) and stop - start < 4:
            if words[stop - 1].endswith((".", "?", "!", ",", ";")):
                break
            if len(" ".join(words[start : stop + 1])) > 25 or ticks[stop + 1] - ticks[start] > 57:
                break
            if stop - start >= 2 and stop + 2 == len(words):
                break
            stop += 1
        group = words[start:stop]
        splits = [(len(group),)]
        splits.extend((i, len(group)) for i in range(1, len(group)))

        def lines(split):
            return [group[a:b] for a, b in zip((0, *split), split)]

        def score(split):
            sizes = [len(" ".join(line)) for line in lines(split)]
            return max(sizes) + (6 if len(sizes) > 1 else 0)

        rows = lines(min(splits, key=score))
        out.append((ticks[start], ticks[stop], rows, ticks[start:stop]))
        start = stop
    return out


@lru_cache(maxsize=60)
def card(width, rows, active):
    # The rightmost 15% belongs to the social player's action rail.
    max_width = int(width * 0.78)
    size = round(width * 0.104)
    for row in rows:
        measure = font(size).getlength(" ".join(row))
        if measure > max_width:
            size = max(1, int(size * max_width / measure))
    face = font(size)
    edge = max(2, round(width * 0.007))
    h = round(1.06 * size)
    layer = Image.new("RGBA", (int(width * 0.84), h * len(rows) + edge * 4))
    draw = ImageDraw.Draw(layer)
    index = 0
    for i, row in enumerate(rows):
        total = sum(face.getlength(word) for word in row) + face.getlength(" ") * (len(row) - 1)
        x = (layer.width - total) / 2
        y = edge * 2 + i * h + h * 0.50
        for word in row:
            emphasis = index == active
            draw.text(
                (x, y + edge * 0.72),
                word,
                font=face,
                anchor="lm",
                fill=DARK,
                stroke_width=edge,
                stroke_fill=DARK,
            )
            draw.text(
                (x, y),
                word,
                font=face,
                anchor="lm",
                fill=YELLOW if emphasis else WHITE,
                stroke_width=edge,
                stroke_fill=DARK,
            )
            x += face.getlength(word) + face.getlength(" ")
            index += 1
    return layer


def caption(image, groups, t):
    for start, end, lines, ticks in groups:
        if start <= t < end:
            active = sum(i <= t for i in ticks) - 1
            rows = tuple(tuple(w.upper() for w in row) for row in lines)
            layer = card(image.width, rows, active)
            age = t - start
            if age < 3:
                scale = (0.94, 0.99, 1.015)[age]
                layer = layer.resize(
                    (round(layer.width * scale), round(layer.height * scale)), Image.Resampling.LANCZOS
                )
            left = int(image.width * 0.46 - layer.width / 2)
            top = int(image.height * 0.642 - layer.height / 2) + max(0, 3 - age) * 3
            image.paste(layer, (left, top), layer)
            return
