"""Tiny generated codec fixtures. No inference, network access or external commands."""

import io

import av
import pytest


def chapter(length, width=128, height=72):
    out = io.BytesIO()
    with av.open(out, "w", format="mp4") as video:
        v = video.add_stream("libx264", rate=30)
        v.width = width
        v.height = height
        v.pix_fmt = "yuv420p"
        a = video.add_stream("aac", rate=48000)
        a.layout = "stereo"
        for index in range(length):
            frame = av.VideoFrame(width, height, "yuv420p")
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


def test_replacing_sound_on_an_odd_frame_boundary_retains_every_picture(tmp_path):
    import wave

    from app.episode_audio import join_pcm
    from app.voice_level_dsp import mux_voice

    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 fixture encoder not installed")
    src = tmp_path / "one.mp4"
    src.write_bytes(chapter(47).getvalue())
    clips = []
    for n in [22, 25]:
        path = tmp_path / f"{n}.wav"
        with wave.open(str(path), "wb") as w:
            w.setparams((2, 2, 48000, 0, "NONE", "not compressed"))
            w.writeframes(bytes(n * 1600 * 4))
        clips.append(path)
    samples = join_pcm(clips, tmp_path / "joined.wav", lambda: None)
    assert samples == 47 * 1600
    report = {"sample_rate": 48000, "audio_start_seconds": 0, "channels": 2, "samples": samples}
    mux_voice(src, tmp_path / "joined.wav", tmp_path / "revised.mp4", report)
    assert not report["video_reencoded"] and report["video_timestamps_preserved"]


def test_remix_only_trusts_a_recorded_regular_file(tmp_path):
    import hashlib

    from app.episode_audio import staged_copy

    folder = tmp_path / "artifacts"
    folder.mkdir()
    original = folder / "take.wav"
    original.write_bytes(b"the take")
    digest = hashlib.sha256(original.read_bytes()).hexdigest()

    def check():
        pass

    assert (
        staged_copy(tmp_path, "artifacts/take.wav", tmp_path / "out.wav", digest, 8, check).read_bytes()
        == b"the take"
    )
    (folder / "alias.wav").symlink_to(original)
    with pytest.raises(ValueError):
        staged_copy(tmp_path, "artifacts/alias.wav", tmp_path / "bad.wav", digest, 8, check)
    with pytest.raises(ValueError):
        staged_copy(tmp_path, "artifacts/take.wav", tmp_path / "bad2.wav", "0" * 64, 8, check)
