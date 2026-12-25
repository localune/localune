"""Deterministic motion graphics on a 30 fps clock, including muted playback."""

from functools import lru_cache

from PIL import Image, ImageDraw

from app.episode_captions import WHITE, YELLOW, caption, font

INK = "#081219"
ACCENT = "#ff693c"
MUTED = "#97a1ae"


def ease(value):
    return 1 - (1 - min(1, max(0, value))) ** 3


def fitted(text, size, width, heavy=True):
    size = max(1, int(size))
    face = font(size, heavy)
    if face.getlength(text) > width:
        face = font(max(1, int(size * width / face.getlength(text))), heavy)
    return face


def label(draw, point, text, size, width, color=WHITE, heavy=True, anchor="lm"):
    text = text.upper()
    draw.text(point, text, fill=color, font=fitted(text, size, width, heavy), anchor=anchor)


def lines(title, limit):
    result = []
    for word in title.split():
        if result and len(word) + len(result[-1]) < limit:
            result[-1] += " " + word
        else:
            result.append(word)
    return result


@lru_cache(maxsize=10)
def slate(width, height):
    # Sparse drafting grid, intentionally subdued under type.
    image = Image.new("RGB", (width, height), INK)
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 52):
        for y in range(0, height, 52):
            draw.ellipse((x, y, x + 2, y + 2), fill="#363b42")
    return image


def title_card(image, cue, t):
    """Reveal the chapter beside a live window on the opening shot."""
    h = image.height
    start = 14
    stop = min(cue.frames - 3, 124)
    if stop - start < 30 or t < start or t >= stop:
        return
    visible = min(ease((t - start) / 13), ease((stop - t) / 10))
    width = int(image.width * 0.42)
    panel = slate(width, h).copy()
    draw = ImageDraw.Draw(panel)
    x = round(width * 0.104)
    draw.rectangle((x, round(h * 0.135), x + 58, round(h * 0.135) + 7), ACCENT)
    label(draw, (x, h * 0.19), cue.channel, 32, width - 2 * x, WHITE, False)
    label(draw, (x, h * 0.37), f"CHAPTER   /   {cue.part + 1:02d}", 31, width - 2 * x, ACCENT)
    words = lines(cue.title, 15)
    size = min(96, round(h * 0.45 / len(words)))
    for i, word in enumerate(words):
        lift = ease((t - start - 2 * i) / 14)
        yy = h * 0.49 + i * size * 1.03 + 36 * (1 - lift)
        label(draw, (x, yy), word, size, width - 2 * x, "#86e4ee" if i == len(words) - 1 else WHITE)
    draw.rectangle((0, h - 8, int(width * (t - start) / (stop - start)), h), ACCENT)
    # Reposition the subject rather than cover the left side of the shot.
    shift = round(width * visible)
    if shift:
        image.paste(image.crop((shift // 2, 0, image.width - shift + shift // 2, h)), (shift, 0))
        image.paste(panel, (shift - width, 0))


def lower_third(image, cue, t):
    """Use a neutral caption. We do not know the object's screen coordinates."""
    if not cue.phrases:
        return
    start = round(cue.frames * 0.19)
    stop = min(cue.frames - 8, start + 102)
    if stop - start < 25 or not start <= t < stop:
        return
    w, h = image.size
    k = min(ease((t - start) / 10), ease((stop - t) / 9))
    text = cue.phrases[0].upper()
    face = fitted(text, 55, w * 0.45)
    panel = Image.new("RGB", (round(face.getlength(text)) + 68, 96), INK)
    draw = ImageDraw.Draw(panel)
    draw.rectangle((0, 0, 8, 96), ACCENT)
    draw.text((34, 46), text, font=face, fill=WHITE, anchor="lm")
    image.paste(panel.crop((0, 0, round(panel.width * k), 96)), (int(w * 0.065), int(h * 0.79)))


def focus_cut(image, cue, t):
    """A second angle using an inset macro of the live center, not an AI repaint."""
    if cue.frames < 84:
        return
    start = round(cue.frames * 0.47)
    stop = min(start + 76, cue.frames - 5)
    if not start <= t < stop:
        return
    k = min(ease((t - start) / 9), ease((stop - t) / 7))
    w, h = image.size
    if w < h:
        x, y, r = int(w * 0.46), int(h * 0.36), int(w * 0.30 * k)
    else:
        x, y, r = int(w * 0.33), int(h * 0.48), int(h * 0.265 * k)
    if r < 6:
        return
    d = int(0.52 * r)
    crop = image.crop((w // 2 - d, h // 2 - d, w // 2 + d, h // 2 + d)).resize(
        (r * 2, r * 2), Image.Resampling.BICUBIC
    )
    mask = Image.new("L", crop.size)
    ImageDraw.Draw(mask).ellipse((0, 0, r * 2 - 1, r * 2 - 1), 255)
    image.paste(crop, (x - r, y - r), mask)
    draw = ImageDraw.Draw(image)
    draw.ellipse((x - r, y - r, x + r, y + r), outline=WHITE, width=4)
    draw.arc((x - r - 9, y - r - 9, x + r + 9, y + r + 9), t * 1.9, t * 1.9 + 105, ACCENT, 7)


def diagram(image, cue, t):
    """Stage two or three named concepts, in order, while keeping the shot alive."""
    if len(cue.phrases) < 2:
        return
    w, h = image.size
    portrait = h > w
    start = round(cue.frames * 0.18)
    end = min(cue.frames - 4, start + 154)
    if not start <= t < end or end - start < 45:
        return
    f = (t - start) / (end - start)
    k = min(ease((t - start) / 10), ease((end - t) / 10))
    width, height = (w, round(h * 0.42)) if portrait else (w, round(h * 0.36))
    panel = slate(width, height).copy()
    draw = ImageDraw.Draw(panel)
    labels = cue.phrases[:2] if cue.mode == "contrast" else cue.phrases
    coordinates = (
        [(int(w * 0.46), int(height * (0.35 + 0.47 * i))) for i in range(len(labels))]
        if portrait
        else [(round(width * (0.5 + i) / len(labels)), int(height * 0.49)) for i in range(len(labels))]
    )
    if portrait and len(labels) > 2:
        coordinates = [(int(w * 0.46), int(height * (0.25 + 0.29 * i))) for i in range(len(labels))]
    radius = 42 if portrait else 50
    for i, (x, y) in enumerate(coordinates):
        phase = f - 0.56 * i / (len(labels) - 1)
        if i:
            a, b = coordinates[i - 1]
            progress = ease((phase + 0.42 / (len(labels) - 1)) * (len(labels) - 1) * 2.5)
            if portrait:
                a = x = round(w * 0.14)
            color = ACCENT if cue.mode == "sequence" else MUTED
            draw.line((a, b, a + (x - a) * progress, b + (y - b) * progress), color, 3)
            if cue.mode == "sequence":
                for m in range(3):
                    distance = (f * 1.8 + m / 3) % 1
                    if distance > progress:
                        continue
                    cx, cy = a + (x - a) * distance, b + (y - b) * distance
                    draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=YELLOW)
        if phase <= 0:
            continue
        if portrait:
            x = round(w * 0.14)
        r = round(radius * ease(phase * 10))
        if r < 1:
            continue
        draw.ellipse((x - r, y - r, x + r, y + r), fill=INK, outline=ACCENT, width=4)
        hand = t * 2.7 + i * 60
        draw.arc((x - r - 8, y - r - 8, x + r + 8, y + r + 8), hand, hand + 68, WHITE, 3)
        if r > 0.75 * radius:
            label(
                draw,
                (x, y),
                chr(65 + i) if cue.mode == "contrast" else f"{i + 1:02}",
                43,
                r * 1.5,
                YELLOW,
                True,
                "mm",
            )
            if portrait:
                label(draw, (x + 85, y), labels[i], 68, w * 0.61)
            else:
                label(draw, (x, y + 121), labels[i], 62, w / len(labels) * 0.86, WHITE, True, "mm")
    if portrait:
        image.paste(panel, (0, round(-height * (1 - k))))
    else:
        image.paste(panel, (0, round(h - height * k)))


def emphasis(image, cue, t):
    if not cue.phrases:
        return
    start = round(cue.frames * 0.32)
    stop = min(cue.frames - 5, start + 81)
    if not start <= t < stop:
        return
    k = min(ease((t - start) / 9), ease((stop - t) / 7))
    w, h = image.size
    y = int(h * 0.73)
    term = cue.phrases[0].upper()
    face = fitted(term, 122, w * 0.70)
    width = int(face.getlength(term) + 80)
    left = 110
    height = 154
    layer = Image.new("RGB", (width, height), YELLOW)
    draw = ImageDraw.Draw(layer)
    draw.text((width / 2, height * 0.48), term, font=face, anchor="mm", fill=INK)
    image.paste(layer.crop((0, 0, round(width * k), height)), (left, y))


def paint(image, cue, t, prev, credit=""):
    w, h = image.size
    short = h > w
    if not cue.presenter:
        if cue.first and not short:
            title_card(image, cue, t)
        elif not short and cue.marks and cue.mode in ("contrast", "sequence", "detail", "emphasis"):
            from app.episode_exhibit import annotate

            annotate(image, cue, t)
        elif cue.mode in ("sequence", "contrast") and not (credit and short):
            diagram(image, cue, t)
        elif cue.mode == "detail":
            if not short:
                lower_third(image, cue, t)
            if not credit:
                focus_cut(image, cue, t)
        elif cue.mode == "emphasis" and not short:
            emphasis(image, cue, t)
    if credit:
        draw = ImageDraw.Draw(image)
        # Keep archive attribution away from player controls and captions.
        pos = (round(w * 0.08), round(h * (0.115 if short else 0.08)))
        face = fitted(credit.upper(), 30 if short else 25, w * 0.74, False)
        draw.text(pos, credit.upper(), font=face, fill=WHITE, stroke_width=3, stroke_fill=INK, anchor="lm")
    if prev is not None and t < 8:
        if cue.transition == "wipe":
            x = round(w * ease((t + 1) / 8))
            if x < w:
                image.paste(prev.crop((x, 0, w, h)), (x, 0))
                ImageDraw.Draw(image).rectangle((x, 0, x + 10, h), ACCENT)
        elif cue.transition == "mix":
            image = Image.blend(prev, image, (t + 1) / 8)
    if short:
        caption(image, cue.groups, t)
    return image
