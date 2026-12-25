"""Film-gate, contact print and annotation layouts on the measured speech clock."""

import math
import re
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps

from app.episode_graphics import ACCENT, WHITE, ease, label

CYAN = "#86e4ee"
INK = "#081219"
RULE = "#294049"


def marks(line, phrases, ticks):
    """Match complete words in order; a repeated label cannot point back in time."""
    words = [re.sub(r"[^\w]", "", w.casefold()) for w in line.split()]
    at = 0
    out = []
    for phrase in phrases:
        target = [re.sub(r"[^\w]", "", w.casefold()) for w in phrase.split()]
        for i in range(at, len(words)):
            if words[i : i + len(target)] == target:
                out.append((ticks[i], phrase))
                at = i + len(target)
                break
    return tuple(out)


@lru_cache(maxsize=3)
def paper(w, h):
    image = Image.new("RGB", (w, h), INK)
    draw = ImageDraw.Draw(image)
    for x in range(0, w, 64):
        draw.line((x, 0, x, h), fill="#0f212a")
    for y in range(0, h, 64):
        draw.line((0, y, w, y), fill="#10222b")
    for x in range(0, w, 256):
        for y in range(0, h, 256):
            draw.line((x - 6, y, x + 6, y), fill=RULE, width=2)
            draw.line((x, y - 6, x, y + 6), fill=RULE, width=2)
    return image


def print_frame(im, size, n, length, *, wide, variant, still=True):
    """Subpixel camera movement. Establish the uncropped frame before cutting tighter."""
    w, h = size
    vertical = w < h
    focus = n / max(1, length - 1)
    tight = not wide and (length < 165 or focus >= 0.5 or variant % 2)
    if tight and still:
        z = 1.0 + 0.096 * (focus if variant % 3 else 1 - focus)
        scale = max(w / im.width, h / im.height) * z
        dx = (im.width - w / scale) * (0.47 + focus * 0.06)
        dy = (im.height - h / scale) * (0.53 - focus * 0.06)
        return im.resize(
            size,
            Image.Resampling.BICUBIC,
            (max(0, dx), max(0, dy), min(im.width, dx + w / scale), min(im.height, dy + h / scale)),
        )
    out = paper(w, h).copy()
    center = h * (0.39 if vertical else 0.5)
    box = (round(w * 0.91), round(h * (0.47 if vertical else 0.83)))
    photo = ImageOps.contain(im, box, Image.Resampling.BICUBIC)
    x, y = (w - photo.width) // 2, round(center - photo.height / 2)
    if still and length > 160 and focus >= 0.54:
        # A second scale on the contact print, leaving edge content in the opening view.
        crop = 0.052 + 0.045 * (focus - 0.54)
        photo = im.resize(
            photo.size,
            Image.Resampling.BICUBIC,
            (im.width * crop, im.height * crop, im.width * (1 - crop), im.height * (1 - crop)),
        )
    out.paste(photo, (x, y))
    draw = ImageDraw.Draw(out)
    for a, b in [(0, 0), (1, 0), (0, 1), (1, 1)]:
        xx = x + a * photo.width + 12 * (2 * a - 1)
        yy = y + b * photo.height + 12 * (2 * b - 1)
        draw.line([(xx + (1 - 2 * a) * 30, yy), (xx, yy), (xx, yy + (1 - 2 * b) * 30)], fill=CYAN, width=3)
    y += photo.height + 30
    draw.line((x, y, x + photo.width, y), fill=RULE, width=2)
    draw.line((x, y, x + round(photo.width * focus), y), fill=ACCENT, width=3)
    return out


def annotate(image, cue, t):
    """Read the actual subject words with the narrator. No invented scale or data."""
    if not cue.marks:
        return
    current = [(idx, at, text) for idx, (at, text) in enumerate(cue.marks) if t >= at - 6]
    if not current:
        return
    i, at, text = current[-1]
    w, h = image.size
    end = min(cue.frames, at + 104)
    k = min(ease((t - at + 6) / 12), ease((end - t) / 12))
    if k <= 0:
        return
    paired = cue.mode in ("contrast", "sequence") and len(cue.marks) > 1
    if not paired:
        # A restrained optical annotation instead of a generic center magnifier.
        width = round(w * (0.48 if cue.mode == "emphasis" else 0.35))
        height = round(h * 0.15)
        tile = paper(width, height).copy()
        draw = ImageDraw.Draw(tile)
        draw.rectangle((0, 0, 9, height), fill=ACCENT)
        label(draw, (44, height * 0.54), text, round(height * 0.57), width - 88, WHITE)
        image.paste(tile.crop((0, 0, int(k * width), height)), (int(w * 0.055), int(h * 0.72)))
        return
    left = int(w * 0.055)
    height = int(h * 0.27)
    width = w - 2 * left
    layer = paper(width, height).copy()
    draw = ImageDraw.Draw(layer)
    y = round(height * 0.38)
    count = len(cue.marks)
    spacing = width / count
    centers = [round((j + 0.5) * spacing) for j in range(count)]
    draw.line((centers[0], y, centers[-1], y), fill=RULE, width=3)
    if i and cue.mode == "sequence":
        head = centers[i - 1] + round(spacing * ease((t - at + 6) / 16))
        draw.line((centers[0], y, head, y), fill=CYAN, width=4)
    for j, x in enumerate(centers):
        active = i == j
        color = ACCENT if active else CYAN if j < i else RULE
        draw.ellipse((x - 40, y - 40, x + 40, y + 40), fill=INK, outline=color, width=3)
        if active:
            for n in range(36):
                a = math.radians(n * 10 + t * 0.55)
                r = 56 if n % 3 else 63
                draw.line(
                    (x + 51 * math.cos(a), y + 51 * math.sin(a), x + r * math.cos(a), y + r * math.sin(a)),
                    fill=color,
                    width=3,
                )
        label(
            draw,
            (x, y),
            chr(65 + j) if cue.mode == "contrast" else str(j + 1).zfill(2),
            41,
            70,
            color,
            True,
            "mm",
        )
        if j <= i:
            label(
                draw,
                (x, height * 0.77),
                cue.marks[j][1],
                58,
                spacing * 0.91,
                WHITE if active else CYAN,
                True,
                "mm",
            )
    k = min(ease((t - cue.marks[0][0] + 6) / 12), ease((end - t) / 12))
    image.paste(layer, (left, round(h - (height + 0.057 * h) * k)))


def signal_plate(size, cue, t):
    """Kinetic type over an abstract ribbon. No inferred measurements or invented labels."""
    w, h = size
    short = h > w
    out = paper(w, h).copy()
    draw = ImageDraw.Draw(out)
    center = round(h * (0.38 if short else 0.63))
    k = t / max(1, cue.frames - 1)
    # Phase changes independently on each contour, with a bright moving crest.
    for j in range(35):
        q = j / 34
        color = ACCENT if j == 17 else (int(12 + 35 * q), int(53 + 83 * q), int(68 + 93 * q))
        path = []
        for x in range(-10, w + 16, 10):
            a = x / w
            scale = math.sin(math.pi * a) ** 2
            y = (
                center
                + (q - 0.5) * h * 0.16
                + scale
                * h
                * (0.07 * math.sin(9 * a + 4 * q + 5 * k) + 0.039 * math.cos(19 * a - 3 * q - 7 * k))
            )
            path.append((x, round(y)))
        draw.line(path, fill=color, width=3 if j == 17 else 2)
    left = round(0.085 * w)
    right = w - left
    y = round(0.14 * h)
    draw.line((left, y, right, y), fill=RULE, width=3)
    draw.line((left, y, left + (right - left) * k, y), fill=ACCENT, width=4)
    label(draw, (left, y - 38), cue.channel, 31, w * 0.42, CYAN)
    label(draw, (right, y - 38), cue.title, 29, w * 0.38, WHITE, False, "rm")
    if short:
        from app.episode_captions import caption

        caption(out, cue.groups, t)
    else:
        selected = next((group for group in reversed(cue.typography) if group[0] <= t), None)
        if selected:
            at, _, rows, ticks = selected
            current = sum(x <= t for x in ticks) - 1
            words = [word.upper() for row in rows for word in row]
            face = label_face(words, w)
            x = left
            y = round(h * 0.34 + 24 * (1 - ease((t - at + 1) / 6)))
            for i, word in enumerate(words):
                draw.text((x, y), word, font=face, fill=ACCENT if i == current else WHITE, anchor="lm")
                x += face.getlength(word + " ")
    return out


def label_face(words, w):
    from app.episode_graphics import fitted

    return fitted(" ".join(words), round(w * 0.093), w * 0.81)


def team_print(image, size, cue, t, credit):
    """Show an intact historical print beside type without covering the people."""
    from app.episode_graphics import lines

    w, h = size
    short = h > w
    out = paper(w, h).copy()
    draw = ImageDraw.Draw(out)
    x = round(w * 0.066)
    y = round(h * (0.133 if short else 0.1))
    label(draw, (x, y), credit, 32, w * 0.41, WHITE, False)
    label(draw, (w - x, y), cue.channel, 32, w * 0.4, CYAN, False, "rm")
    y += 48
    draw.line((x, y, w - x, y), fill=RULE, width=2)
    draw.line((x, y, x + round((w - 2 * x) * t / max(1, cue.frames - 1)), y), fill=ACCENT, width=4)
    if short:
        canvas = (w - 2 * x, round(0.367 * h))
    else:
        canvas = (round(0.565 * w), round(0.69 * h))
    photo = ImageOps.contain(image, canvas, Image.Resampling.BICUBIC)
    px = w - x - photo.width if not short else (w - photo.width) // 2
    py = round((0.358 if short else 0.54) * h) - photo.height // 2
    out.paste(photo, (px, py))
    for a, b in [(0, 0), (1, 0), (1, 1), (0, 1)]:
        dx = px + a * photo.width + (2 * a - 1) * 11
        dy = py + b * photo.height + (2 * b - 1) * 11
        draw.line(((dx + 28 * (1 - 2 * a), dy), (dx, dy), (dx, dy + 28 * (1 - 2 * b))), fill=CYAN, width=3)
    if short:
        from app.episode_captions import caption

        caption(out, cue.groups, t)
    else:
        width = round(w * 0.265)
        label(draw, (x, 0.29 * h), f"CHAPTER    /    {cue.part + 1:02d}", 30, width, ACCENT)
        words = lines(cue.title, 14)
        step = min(79, 0.397 * h / len(words))
        for i, word in enumerate(words):
            y = (0.53 * h) + (i - (len(words) - 1) / 2) * step
            label(draw, (x, y), word, step, width, WHITE)
        draw.line((x, 0.772 * h, x + width, 0.772 * h), fill=RULE, width=2)
        current = next((group for group in reversed(cue.typography) if group[0] <= t), None)
        if current:
            words = [word for row in current[2] for word in row]
            label(draw, (x, 0.83 * h), " ".join(words), 42, width, CYAN)
    return out
