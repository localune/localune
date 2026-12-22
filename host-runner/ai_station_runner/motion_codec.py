"""Bounded media observations shared by the isolated motion renderer tests."""

import json
import subprocess


def probe(installed, path):
    result = subprocess.run(
        [
            installed["ffprobe"],
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-count_frames",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,sample_rate,channels:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=300,
    )
    if len(result.stdout) > 128000:
        raise ValueError("Media inspection exceeded its bound")
    return json.loads(result.stdout)


def check_source(installed, source, path, request):
    if source.kind == "image":
        from PIL import Image

        with Image.open(path) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"} or image.width * image.height > 4096**2:
                raise ValueError("Use inspected PNG, JPEG or WebP images within the image profile")
            image.verify()
        return
    info = probe(installed, path)
    kind = "video" if source.kind == "video" else "audio"
    streams = [s for s in info["streams"] if s.get("codec_type") == kind]
    if len(streams) != 1:
        raise ValueError("Choose one complete inspected video or audio stream")
    seconds = float(info.get("format", {}).get("duration", 0))
    if not 0 < seconds <= 601:
        raise ValueError("Source duration exceeds the motion profile")
    if kind == "video":
        stream = streams[0]
        if not 1 <= stream.get("width", 0) * stream.get("height", 0) <= 4096**2:
            raise ValueError("Video dimensions exceed the motion profile")
        presenter = request.composition.presenter
        if presenter and any(
            media == source.artifact_id and start + frames / 30 > seconds + 1 / 30
            for media, frames, start in presenter.segments(request.composition.frames)
        ):
            raise ValueError("The presenter clip must cover the entire film without looping or freezing")
        for scene in request.composition.scenes:
            if (
                scene.media == source.artifact_id
                and scene.media_start_seconds + scene.duration_frames / 30 > seconds + 1 / 30
            ):
                raise ValueError(
                    "Planned shot exceeds the actual source video; revise timing or generate a longer shot"
                )
    else:
        if (
            streams[0].get("codec_name") != "pcm_s16le"
            or streams[0].get("sample_rate") != "48000"
            or streams[0].get("channels") != 2
        ):
            raise ValueError("Use the canonical 48-kHz stereo PCM soundtrack")
        if abs(seconds - request.composition.frames / 30) > 1 / 48000:
            raise ValueError("Final audio must cover the complete material without cutting speech")


def smooth_cutaway(installed, source, path, request):
    """Interpolate a private *staging copy* of a low-rate presenter before any cuts."""
    film = request.composition
    if not film.cutaways or source.kind != "video":
        return False
    edges = (film.scenes[0], film.scenes[-1])
    if not any(s.media == source.artifact_id for s in edges):
        return False
    if any(s.media == source.artifact_id for s in film.scenes[1:-1]):
        return False
    video = next(s for s in probe(installed, path)["streams"] if s["codec_type"] == "video")
    from fractions import Fraction

    rate = Fraction(video["avg_frame_rate"])
    count = int(video["nb_read_frames"])
    # Bound optical flow to short, low-resolution generated talking shots.
    if not (
        12 <= rate < 24
        and 4 <= count <= 61 * rate
        and 64 <= min(video["width"], video["height"])
        and max(video["width"], video["height"]) <= 768
    ):
        return False
    frames = round(count * 30 / rate)
    target = path.with_suffix(".smooth.mp4")
    # Motion estimation needs future samples even for the final source frame.
    # Limit output to the original time span and keep the canonical mix separate.
    subprocess.run(
        [
            installed["ffmpeg"],
            "-v",
            "error",
            "-nostdin",
            "-n",
            "-xerror",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            "setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop=3,"
            "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:mb_size=8:search_param=16",
            "-frames:v",
            str(frames),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            "3",
            "-crf",
            "13",
            "-pix_fmt",
            "yuv420p",
            str(target),
        ],
        check=True,
        timeout=420,
    )
    result = probe(installed, target)["streams"]
    if (
        len(result) != 1
        or result[0].get("avg_frame_rate") != "30/1"
        or int(result[0].get("nb_read_frames", 0)) != frames
        or any(result[0].get(k) != video[k] for k in ("width", "height"))
    ):
        raise ValueError("Presenter interpolation changed the planned image or duration")
    check_source(installed, source, target, request)
    target.replace(path)
    return True
