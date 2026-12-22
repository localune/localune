"""Tiny generated codec fixtures. No inference, network access or external commands."""

import io

import av
import pytest


def chapter(length):
    out = io.BytesIO()
    with av.open(out, "w", format="mp4") as video:
        v = video.add_stream("libx264", rate=30)
        v.width = 128
        v.height = 72
        v.pix_fmt = "yuv420p"
        a = video.add_stream("aac", rate=48000)
        a.layout = "stereo"
        for index in range(length):
            frame = av.VideoFrame(128, 72, "yuv420p")
            for plane in frame.planes:
                plane.update(bytes([100 + index % 10]) * plane.buffer_size)
            frame.pts = index
            for packet in v.encode(frame):
                video.mux(packet)
            voice = av.AudioFrame(format="fltp", layout="stereo", samples=1600)
            voice.sample_rate = 48000
            voice.pts = 1600 * index
            for plane in voice.planes:
                plane.update(bytes(plane.buffer_size))
            for packet in a.encode(voice):
                video.mux(packet)
        for stream in (v, a):
            for packet in stream.encode(None):
                video.mux(packet)
    out.seek(0)
    return out


def test_lossless_chapter_join_has_no_cumulative_aac_padding():
    from app.episode_join import concatenate

    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 fixture encoder not installed")
    clips = [(chapter(length), length) for length in (47, 59, 61, 83)]
    encoded = []
    for source, _ in clips:
        with av.open(source) as clip:
            encoded.extend(bytes(p) for p in clip.demux(video=0) if p.size)
        source.seek(0)
    target = io.BytesIO()
    report = concatenate(clips, target, lambda: None)
    assert report["frames"] == 250
    target.seek(0)
    with av.open(target) as movie:
        assert movie.streams.video[0].frames == 250
        assert [bytes(p) for p in movie.demux(video=0) if p.size] == encoded
        a = movie.streams.audio[0]
        assert abs(float(a.duration * a.time_base) - 250 / 30) < 0.025


def test_refuse_unexpected_frame_counts_before_join():
    from app.episode_join import concatenate

    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 fixture encoder not installed")
    with pytest.raises(ValueError, match="timing"):
        concatenate([(chapter(40), 41)], io.BytesIO(), lambda: None)
