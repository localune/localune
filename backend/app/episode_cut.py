"""A bounded picture pass over the finished Studio timeline. Keep encoded audio."""

import hashlib
import os
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction

import av
from PIL import Image

from app.artifacts import open_artifact_file
from app.episode_captions import caption_groups, envelope, speech_ticks
from app.episode_exhibit import marks, print_frame
from app.episode_graphics import ACCENT, ease, paint, slate
from app.paths import safe_join
from app.studio_pcm import PAD_FRAMES
from app.studio_production import all_runs
from app.studio_soundtrack import audio_source

FORMAT = {"enable_drefs": "0", "use_absolute_path": "0"}
CLOCK = Fraction(1, 30)


@dataclass
class Cue:
    part: int
    first: bool
    frames: int
    channel: str
    title: str
    mode: str
    phrases: list
    transition: str
    groups: list
    presenter: bool = False
    marks: tuple = ()
    replace: bool = False
    library: bool = False
    typography: tuple = ()


def chapter_cues(session, root, production, part, channel, index, presenter):
    sounds = [
        r
        for r in all_runs(session, production)
        if r.executor_type == "studio_soundtrack" and r.status == "succeeded"
    ]
    if len(sounds) != 1 or sounds[0].owner_id != production.owner_id:
        raise ValueError("Missing or ambiguous episode soundtrack")
    settings = sounds[0].parameters
    short = part["vertical"]
    cues = []
    since_graphic = 0
    for i, (beat, scene) in enumerate(zip(part["beats"], settings["storyboard"]["scenes"], strict=True)):
        if beat["line"].split() != scene["narration"].split():
            raise ValueError("The shot no longer matches the recorded line")
        groups = []
        frames = scene["duration_frames"]
        markers = ()
        editorial = scene["visual_kind"] == "graphics" and not (presenter and not short)
        replace = (editorial or beat.get("screening", {}).get("decision") == "conflict") and bool(
            settings.get("voices")
        )
        if short or replace or (beat.get("phrases") and settings.get("voices")):
            v = settings["voices"][str(i)]
            if (
                audio_source(session, v["artifact_id"], verify=True, measure_pauses="padding_frames" in v)
                != v
            ):
                raise ValueError("Changed voice cue")
            levels = envelope(root, v)
            ticks = speech_ticks(beat["line"], levels, v.get("padding_frames", [PAD_FRAMES])[0], frames)
            if short or replace:
                groups = caption_groups(beat["line"], ticks)
            else:
                markers = marks(beat["line"], beat.get("phrases", []), ticks)
        mode = beat.get("treatment", "scene")
        phrases = beat.get("phrases", [])
        # Leave breathing room between editorial panels and preserve active video.
        if scene["visual_kind"] == "video":
            mode = "action"
        if mode in ("sequence", "contrast", "detail", "emphasis") and cues and cues[-1].mode == mode:
            mode = "scene"
        if mode == "scene" and (since_graphic >= 2 or frames > 258) and phrases:
            mode = "detail" if short or i % 2 else "emphasis"
        since_graphic = since_graphic + 1 if mode in ("scene", "action") else 0
        transition = "cut"
        if i == 0 and not short:
            transition = "wipe"
        elif i % 4 == 2:
            transition = "wipe" if short or mode == "sequence" else "mix"
        cues.append(
            Cue(
                index,
                i == 0,
                frames,
                channel,
                part["title"],
                mode,
                phrases,
                transition,
                groups if short else [],
                bool(presenter and not short and scene["visual_kind"] == "graphics"),
                markers,
                replace,
                scene["visual_kind"] == "library",
                tuple(groups) if replace and not short else (),
            )
        )
    return cues


@contextmanager
def verified_media(root, ref):
    relative = ref["relative_path"]
    path = safe_join(root, relative)
    if path != root / relative or not relative.startswith("artifacts/"):
        raise ValueError("Invalid movie source")
    with open_artifact_file(path) as handle:
        info = os.fstat(handle.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_size != ref["size_bytes"]
            or hashlib.file_digest(handle, "sha256").hexdigest() != ref["sha256"]
        ):
            raise ValueError("Movie changed before final edit")
        handle.seek(0)
        yield handle


def framed(image, size, n, length):
    """Preserve edge content in a portrait cut, including on the shortest screens."""
    from PIL import ImageDraw, ImageOps

    w, h = size
    short = h > w
    board = slate(w, h).copy()
    fraction = n / max(1, length - 1)
    scale = 0.93 + 0.055 * ease(fraction)
    photo = ImageOps.contain(
        image, (round(w * scale), round(h * (0.50 if short else 0.85) * scale)), Image.Resampling.BICUBIC
    )
    x = (w - photo.width) // 2
    y = round(h * (0.36 if short else 0.5)) - photo.height // 2 + round(20 * (1 - ease(n / 8)))
    board.paste(photo, (x, y))
    draw = ImageDraw.Draw(board)
    draw.line(
        (x, y + photo.height + 6, x + round(photo.width * fraction), y + photo.height + 6),
        fill=ACCENT,
        width=5,
    )
    return board


def footage(root, insert, size, check, cue=None):
    """Muted, frame-accurate inserts from vetted local 30 fps H.264 media."""
    if insert["source"].get("kind") == "image":
        with verified_media(root, insert["source"]) as handle, Image.open(handle, formats=["JPEG"]) as image:
            if max(image.size) > 2100:
                raise ValueError("Unexpected archive photograph")
            if cue and insert.get("inspection", {}).get("issue") == "group":
                from app.episode_exhibit import team_print

                for n in range(insert["frames"]):
                    check()
                    yield team_print(image, size, cue, n, insert["credit"])
                return
            for n in range(insert["frames"]):
                check()
                yield print_frame(
                    image,
                    size,
                    n,
                    insert["frames"],
                    wide=not insert.get("inspection", {}).get("center_safe", False),
                    variant=insert["scene"],
                    still=insert.get("inspection", {}).get("issue") != "group",
                )
        return
    with (
        verified_media(root, insert["source"]) as handle,
        av.open(handle, "r", format="mov", options=FORMAT) as src,
    ):
        v = src.streams.video
        if len(v) != 1 or v[0].name != "h264" or v[0].average_rate != 30:
            raise ValueError("Use one 30 fps H.264 insert")
        stream = v[0]
        if not (64 <= stream.width <= 2160 and 64 <= stream.height <= 2160):
            raise ValueError("Unsupported insert dimensions")
        stream.thread_count = 2
        offset = insert["offset"]
        if offset:
            src.seek(int(offset * CLOCK / stream.time_base), stream=stream, backward=True)
        for n, frame in enumerate(src.decode(stream)):
            if n > insert["frames"] + 300:
                raise ValueError("Insert seek exceeded its budget")
            check()
            if frame.pts is None or frame.width != stream.width or frame.height != stream.height:
                raise ValueError("Inconsistent source frames")
            number = round(frame.pts * frame.time_base * 30)
            if number < offset:
                continue
            if number != offset:
                raise ValueError("Incomplete footage")
            offset += 1
            im = frame.to_image()
            w, h = size
            if (
                (im.width > im.height and h > w and not insert.get("inspection", {}).get("center_safe"))
                or im.width < 0.58 * w
                or insert.get("inspection", {}).get("issue") == "group"
            ):
                yield print_frame(
                    im, size, number - insert["offset"], insert["frames"], wide=True, variant=0, still=False
                )
                continue
            if im.size != size:
                scale = max(w / im.width, h / im.height)
                dx, dy = (im.width - w / scale) * insert.get("center", 0.5), (im.height - h / scale) / 2
                im = im.resize(
                    size,
                    Image.Resampling.BICUBIC,
                    (max(0, dx), max(0, dy), min(im.width, dx + w / scale), min(im.height, dy + h / scale)),
                )
            yield im


def render(handle, output, cues, check, *, short, root=None, inserts=()):
    """Re-encode picture once. Hash the AAC bytes and timestamps on both sides."""
    expected = sum(c.frames for c in cues)
    if not cues or not 1 <= expected <= 30 * 3600 or (short and not all(c.groups for c in cues)):
        raise ValueError("Missing edit or caption cues")
    position = 0
    for item in inserts:
        if item["start"] < position or item["start"] + item["frames"] > expected:
            raise ValueError("Overlapping or out-of-range inserts")
        position = item["start"] + item["frames"]

    def digest(h, p):
        h.update(bytes(p))
        h.update(str(p.pts * p.time_base).encode())

    before = hashlib.sha256()
    count = 0
    replacements = iter(inserts)
    insert = next(replacements, None)
    with av.open(handle, "r", format="mov", options=FORMAT) as src:
        if len(src.streams.video) != 1 or len(src.streams.audio) != 1:
            raise ValueError("Expected one picture and one sound track")
        v, a = src.streams.video[0], src.streams.audio[0]
        size = v.width, v.height
        if (v.name, a.name, a.rate, v.average_rate) != ("h264", "aac", 48000, 30) or v.frames != expected:
            raise ValueError("The movie and shot clock disagree")
        if size != ((1080, 1920) if short else (1920, 1080)):
            raise ValueError("Expected a full HD Studio export")
        v.thread_count = 3
        with (
            output.open("xb") as file,
            av.open(
                file, "w", format="mp4", options={"movflags": "+faststart", "movie_timescale": "48000"}
            ) as dst,
        ):
            video = dst.add_stream("libx264", rate=30)
            video.width, video.height = size
            video.pix_fmt = "yuv420p"
            video.options = {"crf": "17", "preset": "veryfast", "threads": "6", "g": "60"}
            audio = dst.add_stream_from_template(a)
            cue_index = 0
            t = 0
            previous = None
            reader = None
            try:
                for packet in src.demux(v, a):
                    if packet.stream.index == a.index:
                        if packet.dts is not None:
                            digest(before, packet)
                            packet.stream = audio
                            dst.mux(packet)
                        continue
                    for frame in packet.decode():
                        if (
                            count >= expected
                            or frame.pts is None
                            or abs(frame.pts * frame.time_base - count * CLOCK) > CLOCK / 4
                        ):
                            raise ValueError("Invalid picture timing")
                        if count % 10 == 0:
                            check()
                        cue = cues[cue_index]
                        credit = ""
                        composed = False
                        if insert and count >= insert["start"]:
                            if reader is None:
                                reader = footage(root, insert, size, check, cue)
                            image = next(reader, None)
                            if image is None:
                                raise ValueError("Insert ran out of frames")
                            credit = insert["credit"]
                            composed = (
                                insert["source"].get("kind") == "image"
                                and insert.get("inspection", {}).get("issue") == "group"
                            )
                            if count + 1 == insert["start"] + insert["frames"]:
                                reader.close()
                                reader = None
                                insert = next(replacements, None)
                        else:
                            image = frame.to_image()
                        if cue.replace and not cue.presenter and not credit:
                            from app.episode_exhibit import signal_plate

                            image = signal_plate(size, cue, t)
                        elif not composed:
                            image = paint(image, cue, t, previous, credit)
                        finished = av.VideoFrame.from_image(image)
                        finished.pts = count
                        finished.time_base = CLOCK
                        for p in video.encode(finished):
                            dst.mux(p)
                        count += 1
                        t += 1
                        if t == cue.frames:
                            cue_index += 1
                            t = 0
                            # Never blend the last caption of one shot with the next.
                            previous = (
                                None if short and any(b == cue.frames for _, b, *_ in cue.groups) else image
                            )
                for p in video.encode(None):
                    dst.mux(p)
            finally:
                if reader:
                    reader.close()
    after = hashlib.sha256()
    with av.open(str(output), format="mov") as test:
        encoded = test.streams.video[0]
        if (
            count != expected
            or encoded.frames != expected
            or encoded.duration * encoded.time_base != count * CLOCK
        ):
            raise ValueError("The edit changed the frame count")
        for p in test.demux(audio=0):
            if p.dts is not None:
                digest(after, p)
    if after.digest() != before.digest() or before.digest() == hashlib.sha256().digest():
        raise ValueError("The edit changed the soundtrack")
    return {
        "frames": count,
        "duration_seconds": count / 30,
        "width": size[0],
        "height": size[1],
        "fps": 30,
        "has_audio": True,
        "visual_edit": 1,
        "burned_captions": short,
        "caption_groups": sum(len(c.groups) for c in cues),
        "inserts": len(inserts),
        "soundtrack_sha256": after.hexdigest(),
    }
