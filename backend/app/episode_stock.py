"""Inspect short archive windows before accepting them. Never copy source audio or metadata."""

import io
import math
import time
from dataclasses import dataclass
from fractions import Fraction

import av
import numpy as np
from PIL import Image, ImageOps

from app.episode_catalog import MIB


@dataclass
class Take:
    data: bytes
    frames: int
    signature: int
    start: float
    center: float


def metrics(gray):
    contrast = float(gray.std())
    dx = np.abs(np.diff(gray, axis=1))
    dy = np.abs(np.diff(gray, axis=0))
    detail = float(dx.mean() + dy.mean())
    return contrast, detail


def signature(gray):
    # A perceptual fingerprint, also catching alternate encodings of the same view.
    small = gray.reshape(8, gray.shape[0] // 8, 8, gray.shape[1] // 8).mean(axis=(1, 3))
    return int.from_bytes(np.packbits(small > np.median(small)).tobytes(), "big")


def photograph(data):
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as image:
        if min(image.size) < 440 or max(image.size) < 850 or image.width * image.height > 20000000:
            raise ValueError("Unsuitable photo geometry")
        image.draft("RGB", (1720, 1080))
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        rgb.thumbnail((2100, 2100), Image.Resampling.LANCZOS)
        gray = np.asarray(rgb.convert("L").resize((128, 80)), dtype=np.float32)
        contrast, detail = metrics(gray)
        if contrast < 17 or detail < 6 or detail > 100:
            raise ValueError("Unusable photograph")
        out = io.BytesIO()
        rgb.info.clear()
        rgb.save(out, "JPEG", quality=94)
        return Take(out.getvalue(), 0, signature(gray), 0.0, 0.5)


def best_window(samples):
    """Scan 5 Hz observations for continuous, sharp motion with no cut or flash."""
    best = None
    # Static black borders can make a blank film leader look rich in contrast.
    usable = [np.std(gray[12:-12, 24:-24]) >= 8 for _, gray in samples]
    for start in range(len(samples) - 10):
        if not usable[start]:
            continue
        score = 0.0
        for end in range(start + 1, min(len(samples), start + 57)):
            now = samples[end][1]
            prev = samples[end - 1][1]
            if not (0.08 < samples[end][0] - samples[end - 1][0] < 0.32):
                break
            contrast, edges = metrics(now)
            diff = np.abs(now - prev)
            change = float(diff.mean())
            if not usable[end] or contrast < 12 or edges < 3 or change > 43 or np.mean(diff > 64) > 0.26:
                break
            score += min(13, change) + min(3, edges / 8)
            n = end - start
            if n < 10 or score / n < 3 or np.mean(np.abs(now - samples[start][1])) < 4:
                continue
            if not best or score > best[0]:
                best = (score, start, end)
    if not best:
        raise ValueError("No suitable motion")
    _, start, end = best
    middle = samples[(start + end) // 2][1]
    activity = np.abs(samples[start][1] - samples[end][1]).mean(axis=0)
    center = float(np.average(np.linspace(0, 1, len(activity)), weights=activity + 1))
    return (
        samples[start][0],
        samples[end][0],
        signature(middle),
        max(0.18, min(0.82, 0.5 + 1.6 * (center - 0.5))),
    )


def motion(data, *, offset=0.0, span=17):
    """Bounded local MP4/WebM reader. Decode a preview and export only the chosen window."""
    remote_window = isinstance(data, Window)
    if remote_window or data[4:8] == b"ftyp":
        fmt = "mov"
    elif data.startswith(b"\x1aE\xdf\xa3"):
        fmt = "matroska"
    else:
        raise ValueError("Unsupported footage")
    deadline = time.monotonic() + 42
    options = {
        "enable_drefs": "0",
        "use_absolute_path": "0",
        "probesize": "2097152",
        "analyzeduration": "3000000",
        "protocol_whitelist": "pipe",
    }
    with av.open(data if remote_window else io.BytesIO(data), format=fmt, options=options) as src:
        if len(src.streams.video) != 1 or len(src.streams) > 5:
            raise ValueError("Unexpected streams")
        v = src.streams.video[0]
        if v.name not in ("h264", "vp8", "vp9") or not 8 <= float(v.average_rate or 0) <= 61:
            raise ValueError("Unsupported video")
        w, h = v.width, v.height
        if min(w, h) < 360 or max(w, h) < 600 or max(w, h) > 2048 or w * h > 2200000:
            raise ValueError("Unsuitable footage size")
        v.thread_count = 2
        v.codec_context.options = {"max_pixels": "2200000"}

        def frames(limit):
            last = -1
            for i, frame in enumerate(src.decode(v)):
                if i >= limit:
                    break
                if time.monotonic() > deadline or frame.pts is None or (frame.width, frame.height) != (w, h):
                    raise ValueError("Unstable footage")
                stamp = float(frame.pts * frame.time_base)
                if stamp <= last or stamp < 0 or stamp > (14400 if remote_window else 1200):
                    raise ValueError("Non-monotone video")
                last = stamp
                yield stamp, frame

        samples = []
        target = offset
        if offset:
            src.seek(int(offset / v.time_base), stream=v, backward=True)
        for stamp, frame in frames(1250):
            if stamp > offset + (span if offset else 42):
                break
            if stamp >= target:
                gray = frame.reformat(width=128, height=80, format="gray").to_ndarray().astype(np.float32)
                samples.append((stamp, gray))
                target += 0.2
        first, last, fingerprint, center = best_window(samples)
        src.seek(int(first / v.time_base), stream=v, backward=True)
        payload = io.BytesIO()
        count = 0
        with av.open(payload, "w", format="mp4") as output:
            video = output.add_stream("libx264", rate=30)
            video.width, video.height = w - w % 2, h - h % 2
            video.pix_fmt = "yuv420p"
            video.options = {"crf": "16", "preset": "veryfast", "threads": "3", "g": "30"}
            for stamp, frame in frames(1250):
                if stamp < first - 0.001:
                    continue
                if stamp > last + 0.001:
                    break
                if stamp - first - count / 30 > 0.2:
                    raise ValueError("Gap in motion")
                while count / 30 <= stamp - first + 0.001:
                    picture = frame.reformat(width=video.width, height=video.height, format="yuv420p")
                    picture.pts = count
                    picture.time_base = Fraction(1, 30)
                    for packet in video.encode(picture):
                        output.mux(packet)
                    count += 1
                if payload.tell() > 32 * MIB:
                    raise ValueError("Large insert")
            for packet in video.encode(None):
                output.mux(packet)
        if (
            count < 60
            or count > 340
            or not math.isclose(count / 30, last - first, abs_tol=0.07)
            or payload.tell() > 32 * MIB
        ):
            raise ValueError("Incomplete motion")
        return Take(payload.getvalue(), count, fingerprint, round(first, 3), round(center, 3))


class Window:
    """A read-only sparse view of a fast-start movie. No network callbacks, no gap filling."""

    def __init__(self, head, body, start, total):
        self.segments = ((start, body), (0, head))
        self.total = total
        self.pos = 0

    def seek(self, offset, whence=0):
        pos = (0, self.pos, self.total)[whence] + offset
        if not 0 <= pos <= self.total:
            raise OSError("Outside source")
        self.pos = pos
        return pos

    def tell(self):
        return self.pos

    def read(self, n):
        for start, block in self.segments:
            i = self.pos - start
            if 0 <= i < len(block):
                chunk = block[i : i + max(0, n)]
                self.pos += len(chunk)
                return chunk
        return b""


def reel_window(stream, total, offset, duration):
    """Use packet positions rather than assuming a constant bitrate across a reel."""
    from bisect import bisect_left

    index = stream.index_entries
    if len(index):

        def position(time):
            at = bisect_left(index, int(time / stream.time_base), key=lambda row: row.timestamp)
            return index[at].pos if at < len(index) else total

        first = max(0, position(max(0, offset - 5)) - MIB)
        last = min(total, position(offset + 18) + MIB)
        if 0 <= first < last <= total and last - first <= 31 * MIB:
            return first, last - first
    width = min(total, 24 * MIB)
    return min(total - width, max(0, int(total * offset / duration) - width // 3)), width


def probe(head, total, count):
    with av.open(
        Window(head, b"", total, total),
        format="mov",
        options={
            "enable_drefs": "0",
            "use_absolute_path": "0",
            "protocol_whitelist": "pipe",
            "probesize": "1048576",
            "analyzeduration": "1000000",
        },
    ) as src:
        v = src.streams.video[0]
        if (
            v.name != "h264"
            or not 360 <= min(v.width, v.height)
            or max(v.width, v.height) < 600
            or max(v.width, v.height) > 2048
        ):
            raise ValueError("Unsuitable archive reel")
        duration = float((v.duration or 0) * v.time_base)
        if not 30 <= duration <= 14400:
            raise ValueError("Unsuitable archive length")
        offsets = [round((i + 0.5) / count * duration, 2) for i in range(count)]
        return [(t, *reel_window(v, total, t, duration)) for t in offsets]


def coverage_order(windows, avoid):
    """Sample the least covered intervals first, even on a partial fetch."""
    remaining = list(windows)
    covered = list(avoid)
    if remaining and not covered:
        middle = remaining.pop(len(remaining) // 2)
        yield middle
        covered.append(middle[0])
    while remaining:
        row = max(remaining, key=lambda r: min(abs(r[0] - t) for t in covered))
        remaining.remove(row)
        yield row
        covered.append(row[0])


async def sample_reel(budget, url, guard, *, count=4, avoid=()):
    """Sample several distinct windows from a long reel under the shared transfer cap."""
    import asyncio
    import hashlib

    head_info = {}
    head = await guard(budget.get(url, span=(0, 4 * MIB - 1), headers_out=head_info))
    if not head or not head_info.get("etag") or head_info["etag"].startswith("W/") or head[4:8] != b"ftyp":
        return []
    size = head_info["total"]
    if size == len(head):
        return [(await guard(asyncio.to_thread(motion, head)), hashlib.sha256(head).hexdigest(), None)]
    windows = await guard(asyncio.to_thread(probe, head, size, count))
    selected = []
    used = list(avoid)
    gaps = 0
    for offset, start, width in coverage_order(windows, avoid):
        if any(offset - 12 < prior < offset + 17 for prior in used):
            continue
        if budget.remaining < width + 45 * MIB or budget.requests < 15:
            break
        info = {}
        body = await guard(budget.get(url, span=(start, start + width - 1), headers_out=info))
        if not body and (not info or info == head_info) and gaps < 3:
            gaps += 1
            continue
        if not body or info != head_info:
            break
        gaps = 0
        try:
            take = await guard(asyncio.to_thread(motion, Window(head, body, start, size), offset=offset))
        except (ValueError, OverflowError, OSError, EOFError, av.error.FFmpegError):
            continue
        digest = hashlib.sha256(head + body).hexdigest()
        spans = [[0, len(head)], [start, len(body)]]
        selected.append((take, digest, spans))
        used.append(take.start)
        # A montage may contain multiple scenes inside the same fetched packet window.
        # Inspect the larger unused side once, with a separation margin and no network call.
        after = take.start + take.frames / 30 + 0.6
        before = take.start - offset - 0.6
        if before > offset + 17 - after:
            at, span = offset, before
        else:
            at, span = after, offset + 17 - after
        if span < 4 or take.frames >= 255 or len(selected) >= count + 6:
            continue
        try:
            extra = await guard(
                asyncio.to_thread(motion, Window(head, body, start, size), offset=at, span=span)
            )
        except (ValueError, OverflowError, OSError, EOFError, av.error.FFmpegError):
            continue
        if (extra.signature ^ take.signature).bit_count() > 10:
            selected.append((extra, digest, spans))
            used.append(extra.start)
    return selected
