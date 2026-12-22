"""Public short-video retrieval and local demux for Chat workers."""

import asyncio
import io
import time
import wave
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx

from app.http_fetch import MAX_REDIRECTS, REDIRECTS, pinned_request, public_addresses, public_url

MAX_MEDIA = 96 * 1024**2
MAX_COMPANION_AUDIO = 12 * 1024**2
MAX_METADATA = 8 * 1024**2


class MediaUnavailable(ValueError):
    """Safe public error without request URLs or provider diagnostics."""


def unwrap(url):
    parsed = urlsplit(url)
    if (
        parsed.hostname in {"l.messenger.com", "l.facebook.com", "lm.facebook.com"}
        and parsed.path == "/l.php"
    ):
        targets = parse_qs(parsed.query).get("u", [])
        if len(targets) != 1 or not public_url(targets[0]):
            raise ValueError("Invalid shared video URL")
        return targets[0]
    return url


def media_format(data):
    if data[4:8] == b"ftyp":
        return "mov"
    if data[:4] == b"\x1aE\xdf\xa3":
        return "matroska"
    raise ValueError("Use an MP4, MOV or WebM file")


def extract_audio(data, seconds, check, *, video_required):
    """Decode only a known container in memory. Never open external media references."""
    import av

    fmt = media_format(data)
    buf = io.BytesIO()
    limit = (seconds or 300) * 16000
    count = 0
    with (
        av.open(
            io.BytesIO(data),
            format=fmt,
            options={"enable_drefs": "0", "use_absolute_path": "0", "protocol_whitelist": "pipe"},
        ) as media,
        wave.open(buf, "wb") as target,
    ):
        # wave.close() validates the header even on an early input error.
        target.setparams((1, 2, 16000, 0, "NONE", ""))
        if video_required and not media.streams.video:
            raise ValueError("Choose a video with a picture and speech")
        if not media.streams.audio:
            raise ValueError("This video has no audio track")
        stream = media.streams.audio[0]
        if (
            stream.codec_context.channels not in (1, 2)
            or not 8000 <= stream.codec_context.sample_rate <= 96000
        ):
            raise ValueError("Use mono or stereo speech")
        stream.thread_count = 1
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)

        def write(frame):
            nonlocal count
            for part in resampler.resample(frame):
                if not seconds and count + part.samples > limit:
                    raise ValueError("Select up to five minutes of source speech")
                n = min(part.samples, limit - count)
                target.writeframesraw(bytes(part.planes[0])[: 2 * n])
                count += n

        for frame in media.decode(stream):
            check()
            write(frame)
            if seconds and count >= limit:
                break
        else:
            write(None)
    if count < 1600:
        raise ValueError("The source has no usable speech recording")
    return buf.getvalue()


class PublicMedia:
    """Short-lived budget shared by the extractor, DNS, redirects and media."""

    def __init__(self, check, *, destination=None):
        self.check = check
        self.remaining = 24
        from app.podcast_media import MAX_SOURCE

        self._companion_audio = None
        self.destination = destination
        self.limit = MAX_SOURCE if destination is not None else MAX_MEDIA
        self.bytes_left = self.limit + 24 * 1024**2
        self.end = time.monotonic() + (1800 if destination is not None else 240)

    def guard(self):
        self.check()
        if time.monotonic() > self.end:
            raise ValueError("Source video download timed out")

    def read(self, url, *, limit=None, headers=None, player=None):
        for attempt in range(2):
            try:
                return self._read(url, limit, headers, player)
            except httpx.TransportError:
                if attempt:
                    raise
                self.guard()

    def _read(self, url, limit, headers, player):
        for _ in range(MAX_REDIRECTS + 1):
            self.guard()
            self.remaining -= 1
            if self.remaining < 0 or not public_url(url):
                raise ValueError("Invalid or excessive public video requests")
            if player is not None and not (
                urlsplit(url)._replace(query="", fragment="").geturl()
                == "https://www.youtube.com/youtubei/v1/player"
                and isinstance(player, bytes)
                and len(player) <= 8192
            ):
                raise ValueError("Only a YouTube player metadata query is supported")
            original = httpx.URL(url)
            addresses = asyncio.run(public_addresses(original.host))
            address = next((a for a in addresses if ":" not in a), addresses[0])
            pinned, authority, extensions = pinned_request(url, address)
            with (
                httpx.Client(trust_env=False, timeout=12) as client,
                client.stream(
                    "POST" if player is not None else "GET",
                    pinned,
                    headers={**(headers or {}), **authority, "Accept-Encoding": "identity"},
                    content=player,
                    extensions=extensions,
                ) as response,
            ):
                if response.status_code in REDIRECTS and player is None and response.headers.get("location"):
                    url = urljoin(url, response.headers["location"])
                    headers = {"Range": headers["Range"]} if headers and "Range" in headers else None
                    continue
                if response.status_code >= 500:
                    raise httpx.TransportError("Temporary video provider failure")
                if (
                    response.status_code != 200
                    and not (
                        response.status_code == 206
                        and response.headers.get("content-range")
                        == f"bytes 0-{int(response.headers.get('content-length', 0)) - 1}/{response.headers.get('content-length')}"
                    )
                ) or response.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError("The platform did not return a readable public video")
                # Extractor metadata always has its own small in-memory limit.
                sink = self.destination if limit is None else None
                if sink is not None:
                    sink.seek(0)
                    sink.truncate(0)
                result = sink if sink is not None else io.BytesIO()
                maximum = self.limit if limit is None else limit
                for chunk in response.iter_raw(chunk_size=65536):
                    self.guard()
                    self.bytes_left -= len(chunk)
                    if result.tell() + len(chunk) > maximum or self.bytes_left < 0:
                        raise ValueError("Public media exceeds the download budget")
                    result.write(chunk)
                if sink is not None:
                    size = result.tell()
                    if response.headers.get("content-length") is not None and size != int(
                        response.headers["content-length"]
                    ):
                        raise ValueError("Incomplete podcast download")
                    result.seek(0)
                    return url, dict(response.headers), size
                return url, dict(response.headers), result.getvalue()
        raise ValueError("Too many public video redirects")

    def download(self, source, *, player_allowed, picture=False):
        from yt_dlp import YoutubeDL
        from yt_dlp.extractor.tiktok import TikTokIE
        from yt_dlp.extractor.vimeo import VimeoIE
        from yt_dlp.extractor.youtube import YoutubeIE
        from yt_dlp.networking import Response
        from yt_dlp.networking.exceptions import TransportError

        self._companion_audio = None
        url = unwrap(source)
        extractor = next((ie for ie in (YoutubeIE, VimeoIE, TikTokIE) if ie.suitable(url)), None)
        if extractor is None:
            return self.read(url)[2]
        transport = self

        class Metadata(YoutubeDL):
            # No downloader, plugin selection, external JS, ffmpeg or arbitrary URL handlers.
            def urlopen(self, req):
                if req.method != "GET" and not (
                    player_allowed and extractor is YoutubeIE and req.method == "POST" and req.data
                ):
                    raise TransportError("Unsupported media request")
                headers = {
                    k: v
                    for k, v in req.headers.items()
                    if k.lower()
                    in {
                        "x-goog-visitor-id",
                        "origin",
                        "user-agent",
                        "accept-language",
                        "accept",
                        "content-type",
                        "x-youtube-client-name",
                        "x-youtube-client-version",
                    }
                }
                try:
                    final, response, data = transport.read(
                        req.url,
                        limit=MAX_METADATA,
                        headers=headers,
                        player=req.data if req.method == "POST" else None,
                    )
                except (ValueError, httpx.HTTPError) as exc:
                    raise TransportError("Video metadata unavailable") from exc
                return Response(io.BytesIO(data), final, response)

        with Metadata(
            {
                "quiet": True,
                "no_warnings": True,
                "cachedir": False,
                "js_runtimes": {},
                "extractor_retries": 0,
                "noplaylist": True,
            },
            auto_init=False,
        ) as client:
            from yt_dlp.utils import ExtractorError

            for attempt in range(2):
                self.guard()
                try:
                    info = extractor(client).extract(url)
                    break
                except ExtractorError as error:
                    if error.expected:
                        reason = str(error).casefold()
                        if any(hint in reason for hint in ("sign in", "login", "captcha", "private video")):
                            raise MediaUnavailable("The platform requires access verification.") from None
                        if "rate-limit" in reason:
                            raise MediaUnavailable("The platform temporarily limited requests.") from None
                        raise MediaUnavailable("The platform did not offer public playback.") from None
                    if attempt:
                        raise MediaUnavailable("Could not decode the video metadata.") from None
        if info.get("is_live") or info.get("_type", "video") != "video":
            raise ValueError("Select a single recorded public video")
        formats = [
            f
            for f in info.get("formats", [])
            if not f.get("has_drm")
            and f.get("ext") in {"mp4", "m4a", "webm"}
            and f.get("protocol", "https") in {"http", "https"}
            and public_url(f.get("url"))
            and (f.get("filesize") or 0) <= self.limit
        ]
        choices = [
            f
            for f in formats
            if f.get("vcodec" if picture else "acodec") != "none"
            and (not picture or (f.get("vcodec") and 0 < (f.get("height") or 0) <= 1080))
        ]
        if not choices and picture:
            raise MediaUnavailable("No compatible public video track. Choose a public MP4 or WebM.")
        if not choices:
            raise ValueError("No compatible public audio track. Attach the video file instead.")
        selected = max(
            choices,
            key=lambda f: (
                (-abs(f["height"] - 360), f.get("ext") == "mp4", -(f.get("filesize") or 0))
                if picture
                else (
                    f.get("vcodec") == "none",
                    f.get("language_preference") or 0,
                    f.get("abr") or f.get("tbr") or 0,
                    f.get("ext") == "webm",
                    f.get("filesize") or 0,
                    -(f.get("height") or 0),
                )
            ),
        )
        result = self._download_track(selected)
        if picture and selected.get("acodec") == "none" and self.destination is None:
            # Adaptive streams share one extraction and the original network budget.
            # Keep the optional companion in this reader instance only.
            audio = [
                f
                for f in formats
                if f.get("vcodec") == "none"
                and f.get("acodec") not in {None, "none"}
                and (f.get("filesize") or 0) <= min(MAX_COMPANION_AUDIO, self.bytes_left)
            ]
            self._companion_audio = max(
                audio, key=lambda f: (f.get("ext") == "m4a", f.get("abr") or 0), default=None
            )
        return result

    def companion_audio(self):
        track, self._companion_audio = self._companion_audio, None
        return self._download_track(track, limit=MAX_COMPANION_AUDIO) if track else None

    def _download_track(self, selected, **options):
        size = selected.get("filesize")
        end = size - 1 if type(size) is int and size > 0 else ""
        media = self.read(selected["url"], headers={"Range": f"bytes=0-{end}"}, **options)[2]
        if size and size != (len(media) if self.destination is None else media):
            raise ValueError("Incomplete source media")
        return media
