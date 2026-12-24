"""CPU-only tests for documentaries. No model or remote assets are needed."""

import hashlib
from uuid import uuid4

import av
import numpy as np
import pytest
from app.episode_captions import caption_groups, speech_ticks
from app.episode_cut import Cue, render, verified_media
from app.episode_direction import moving_indices, supports_motion, treatment
from app.episode_editor import Episode
from app.studio_episodes import plan_part
from test_episode_join import chapter


def test_caption_timing_tracks_pauses_and_preserves_every_word():
    line = "Look over here, the gears are turning again."
    levels = np.r_[np.zeros(20), np.ones(100), np.zeros(48), np.ones(170), np.zeros(20)] * 2500
    ticks = speech_ticks(line, levels, 6, 125)
    assert ticks[0] == 11 and 40 <= ticks[3] <= 58 and ticks[-1] < 120
    groups = caption_groups(line, ticks)
    assert [w for _, _, rows, _ in groups for row in rows for w in row] == line.split()
    assert all(1 <= len(rows) <= 2 and 1 <= len(times) <= 4 for _, _, rows, times in groups)
    assert all(a[1] == b[0] for a, b in zip(groups, groups[1:]))
    with pytest.raises(ValueError, match="silent"):
        speech_ticks(line, np.zeros(320), 3, 92)
    with pytest.raises(ValueError, match="clock"):
        caption_groups("a b", [1, 1, 7])


def test_extractive_panels_and_multiple_real_motion_slots():
    line = "Water turns the wheel and the gears move."
    assert treatment(
        line, dict(treatment="sequence", phrases=["water", "levitates", "the wheel", "gears"])
    ) == {"treatment": "sequence", "phrases": ["Water", "the wheel", "gears"]}
    assert treatment(line, dict(treatment="contrast", phrases=["gears", "Water"]))["treatment"] == "detail"
    beats = [
        dict(
            line=line,
            shot="Overhead view of an iron gear",
            label="",
            treatment="action" if i in (1, 5, 11) else "scene",
        )
        for i in range(16)
    ]
    assert moving_indices(beats, False) == {1, 5, 11}
    assert moving_indices(beats[:8], True) == {1, 5}
    assert not supports_motion({"available": False}, False)
    assert not supports_motion({"available": True, "operation_recipe": {"image_required": True}}, False)
    assert not supports_motion({"available": True, "operation_recipe": {"width": 1280, "height": 704}}, True)
    cfg = Episode(client_request_id=uuid4(), channel="Field notes", model="fake", portrait=uuid4())
    for short in [True, False]:
        part = dict(title="Water", vertical=short, beats=beats)
        shots = plan_part(cfg, part, 0).scenes
        assert sum(s.visual_kind == "video" for s in shots) == (2 if short else 3)
        assert not any(
            s.visual_kind == "video"
            for s in plan_part(cfg.model_copy(update={"motion": False}), part, 0).scenes
        )


def test_full_hd_words_are_pixels_and_sound_packets_are_unchanged(tmp_path):
    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 fixture encoder not installed")
    raw = chapter(15, 1080, 1920)
    output = tmp_path / "test.mp4"
    groups = caption_groups("ONE TURN", [0, 7, 15])
    cue = Cue(0, True, 15, "Desk", "Wheel", "scene", [], "cut", groups)

    def packets(source):
        with av.open(source) as movie:
            return [(p.pts * p.time_base, bytes(p)) for p in movie.demux(audio=0) if p.size]

    original = packets(raw)
    raw.seek(0)
    info = render(raw, output, [cue], lambda: None, short=True)
    assert info["frames"] == 15 and info["burned_captions"] and info["caption_groups"] == 1
    assert packets(str(output)) == original
    locations = []
    with av.open(str(output)) as movie:
        assert len(movie.streams) == 2
        for i, frame in enumerate(movie.decode(video=0)):
            if i not in (4, 11):
                continue
            r, g, b = frame.to_ndarray(format="rgb24").transpose(2, 0, 1)
            y, x = np.nonzero((r > 225) & (g > 170) & (b < 100))
            assert len(y) > 500 and 1000 < y.min() < y.max() < 1440 and 30 < x.min() < x.max() < 930
            locations.append(x.mean())
    assert locations[1] > locations[0] + 80
    with pytest.raises(ValueError, match="Overlapping"):
        render(raw, output, [cue], lambda: None, short=True, inserts=[dict(start=1, frames=15)])
    cue.groups = []
    with pytest.raises(ValueError, match="Missing"):
        render(raw, output, [cue], lambda: None, short=True)


def test_edited_footage_checks_file_identity(tmp_path):
    path = tmp_path / "artifacts" / "input.mp4"
    path.parent.mkdir()
    path.write_bytes(b"first")
    ref = dict(relative_path="artifacts/input.mp4", size_bytes=5, sha256=hashlib.sha256(b"first").hexdigest())
    with verified_media(tmp_path, ref) as stream:
        assert stream.read() == b"first"
    path.write_bytes(b"other")
    with pytest.raises(ValueError, match="changed"), verified_media(tmp_path, ref):
        pass
    path.write_bytes(b"first")
    (tmp_path / "another").hardlink_to(path)
    with pytest.raises((ValueError, OSError)), verified_media(tmp_path, ref):
        pass
