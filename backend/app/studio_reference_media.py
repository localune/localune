"""Measure public reference footage locally. Never feed source pixels to generation."""

import base64
import io
import statistics
import wave

import av
import numpy as np
from PIL import Image, ImageOps

from app.source_media import extract_audio, media_format


def inspect_track(data, check, *, take_seconds=None):
    """Sample by media time, not frame number, including variable frame rate clips."""
    options = {"enable_drefs": "0", "use_absolute_path": "0", "protocol_whitelist": "pipe"}
    with av.open(io.BytesIO(data), format=media_format(data), options=options) as container:
        if not container.streams.video:
            raise ValueError("Choose a reference with a picture")
        video = container.streams.video[0]
        if not 0 < video.width * video.height <= 4096 * 2160:
            raise ValueError("Choose reference footage up to 4K")
        video.thread_count = 2
        video.codec_context.options = {"max_pixels": str(4096 * 2160)}
        first = previous = None
        frames = []
        cuts = [0.0]
        next_sample = 0
        for index, frame in enumerate(container.decode(video)):
            check()
            if index >= 36000 or frame.time is None or frame.width * frame.height > 4096 * 2160:
                raise ValueError("Choose a short, timed reference up to 4K")
            if first is None:
                first = frame.time
            t = frame.time - first
            if not 0 <= t <= 300:
                raise ValueError("Use up to five minutes of reference footage")
            if take_seconds and t >= take_seconds:
                break
            if take_seconds:
                if len(frames) == 3 or t < (0.08, 0.46, 0.84)[len(frames)] * take_seconds:
                    continue
            else:
                if t < next_sample:
                    continue
                next_sample = t + 0.18
                small = frame.reformat(width=48, height=28, format="rgb24").to_ndarray().astype(np.int16)
                if previous is not None and t - cuts[-1] > 0.65 and np.abs(small - previous).mean() > 36:
                    cuts.append(t)
                previous = small
            if take_seconds or len(frames) <= t:
                w, h = frame.width, frame.height
                scale = min(864 / w, 864 / h, 1) if take_seconds else min(320 / w, 240 / h)
                frames.append(
                    frame.reformat(
                        width=max(1, int(w * scale)), height=max(1, int(h * scale)), format="rgb24"
                    ).to_image()
                )
        if take_seconds:
            if len(frames) != 3:
                raise ValueError("The generated take is shorter than its review window")
            return frames
        if len(frames) < 2:
            raise ValueError("The reference has too little timed footage")
        seconds = round(t, 2)
        rhythm = [b - a for a, b in zip(cuts, [*cuts[1:], seconds], strict=True) if b - a > 0.6]
        # A compact contour preserves the slow reveal and the fast passages
        # of an edit without carrying any media or individual frame identifiers.
        groups = np.array_split(rhythm, min(len(rhythm), 12)) if rhythm else []
        count = min(len(frames), 18)
        cols = 3
        sheet = Image.new("RGB", (cols * 322, ((count + cols - 1) // cols) * 192))
        for i, k in enumerate(np.linspace(0, len(frames) - 1, count, dtype=int)):
            image = ImageOps.contain(frames[k], (320, 190))
            sheet.paste(
                image,
                (i % cols * 322 + (322 - image.width) // 2, i // cols * 192 + (192 - image.height) // 2),
            )
        buf = io.BytesIO()
        sheet.save(buf, "JPEG", quality=90)
        return {
            "seconds": seconds,
            "cuts_estimate": len(cuts) - 1,
            "median_shot_seconds": round(statistics.median(rhythm), 2) if rhythm else seconds,
            "pace_seconds": [round(float(np.median(group)), 2) for group in groups],
            "samples": count,
            "aspect": "portrait"
            if video.width < video.height
            else "landscape"
            if video.width > video.height
            else "square",
        }, {
            "type": "image_url",
            "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
            },
        }


def pulse(data, check):
    """Approximate beat from repeated broadband attacks. Abstain on weak periodicity."""
    with wave.open(io.BytesIO(extract_audio(data, 60, check, video_required=False))) as f:
        samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
    if len(samples) < 8 * 16000:
        return None
    windows = np.lib.stride_tricks.sliding_window_view(samples, 512)[::160]
    spectrum = np.abs(np.fft.rfft(windows * np.hanning(512), axis=1))
    onset = np.maximum(0, np.diff(np.log1p(spectrum), axis=0)).mean(axis=1)
    onset -= onset.mean()
    scores = np.correlate(onset, onset, "full")[len(onset) - 1 :]
    # Favour a beat with repeated accents over an isolated syncopation.
    lags = np.arange(30, 91)
    lag = int(lags[np.argmax(scores[lags] + 0.5 * scores[2 * lags] + 0.25 * scores[3 * lags])])
    if scores[0] and scores[lag] > 0.18 * scores[0]:
        return round(6000 / lag)
    return None


def brand_card(raw, aspect):
    """Place the supplied artwork intact, with safe margins and an adaptive matte."""
    with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as img:
        if img.width * img.height > 16000000 or getattr(img, "is_animated", False):
            raise ValueError("Use a still logo up to 16 megapixels")
        logo = ImageOps.exif_transpose(img).convert("RGBA")
    if not logo.getbbox():
        raise ValueError("The supplied logo is transparent")
    w, h = {"landscape": (1920, 1080), "portrait": (1080, 1920), "square": (1080, 1080)}[aspect]
    mark = ImageOps.contain(logo, (int(w * 0.52), int(h * 0.42)), Image.Resampling.LANCZOS)
    sample = np.array(logo.resize((96, 96)))
    ink = sample[sample[:, :, 3] > 64, :3]
    if not len(ink):
        raise ValueError("The supplied logo has no visible detail")
    # Prefer separation for the least visible parts of mixed light/dark artwork.
    lum = ink @ np.array([0.2126, 0.7152, 0.0722])
    level = max((248, 16), key=lambda matte: np.percentile(np.abs(lum - matte), 10))
    card = Image.new("RGB", (w, h), (level,) * 3)
    card.paste(mark, ((w - mark.width) // 2, (h - mark.height) // 2), mark)
    output = io.BytesIO()
    card.save(output, "PNG")
    return output.getvalue()
