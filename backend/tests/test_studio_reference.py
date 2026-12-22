"""Offline checks for reference analysis, isolation and shot planning."""

import asyncio
import io
import json
from types import SimpleNamespace
from uuid import uuid4

import av
import pytest
from app.studio_assistant_contract import StudioIntent, ready_studio_action
from app.studio_montage import direct, rhythm
from app.studio_reference import bind
from app.studio_reference_media import brand_card, inspect_track
from PIL import Image


def test_public_reference_roles_are_frozen_by_alias_not_keywords():
    sources = {"input:source:1": "https://example.org/a", "input:source:2": "https://example.org/b"}
    root = SimpleNamespace(
        parameters={
            "controller_reference_policy": "film-v1",
            "content": " / ".join(sources.values()),
            "web_search": {"enabled": True},
        }
    )
    intent = StudioIntent(reference_film="input:source:2", brand_logo="input:source:1")
    assert bind(root, intent, {}) == {
        "film": {"url": sources["input:source:2"]},
        "logo": {"url": sources["input:source:1"]},
    }
    root.parameters["web_search"]["enabled"] = False
    with pytest.raises(ValueError, match="Enable Web"):
        bind(root, intent, {})
    root.parameters["web_search"]["enabled"] = True
    with pytest.raises(ValueError, match="supplied inputs"):
        bind(root, StudioIntent(reference_film="https://example.org/new"), {})
    root.parameters["mcp_capabilities"] = ["studio"]
    with pytest.raises(ValueError, match="local Chat"):
        bind(root, intent, {})


def test_attachment_role_and_action_use_only_supplied_inputs():
    intent = StudioIntent(reference_film="input:source:1", brand_logo="input:image:1")
    item = {"kind": "studio_material", "description": "Campaign", "studio": intent.model_dump()}
    context = dict(
        missing_outcomes=[item],
        outcomes=[item],
        tools=["studio.produce"],
        instruction="make a film",
        sources={"input:source:1": "https://example.org/source"},
    )
    action = ready_studio_action(context)
    assert action["arguments"]["references"] == ["input:image:1"]
    assert ready_studio_action(dict(context, observations=[{"tool": "studio.produce"}])) is None
    with pytest.raises(ValueError, match="distinct"):
        StudioIntent(reference_film="input:source:1", brand_logo="input:source:1")


def test_contact_sheet_measures_time_and_discontinuities():
    data = io.BytesIO()
    with av.open(data, mode="w", format="mp4") as output:
        stream = output.add_stream("mpeg4", rate=10)
        stream.width, stream.height = 80, 48
        for color in ("black", "white", "black"):
            for _ in range(10):
                for packet in stream.encode(av.VideoFrame.from_image(Image.new("RGB", (80, 48), color))):
                    output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)
    stats, sheet = inspect_track(data.getvalue(), lambda: None)
    from app.studio_reference_media import pulse

    with pytest.raises(ValueError, match="no audio track"):
        pulse(data.getvalue(), lambda: None)
    strip = inspect_track(data.getvalue(), lambda: None, take_seconds=3)
    assert len(inspect_track(data.getvalue(), lambda: None, take_seconds=1)) == 3
    assert len(strip) == 3 and strip[0].getpixel((0, 0))[0] < 10 and strip[1].getpixel((0, 0))[0] > 240
    assert stats["cuts_estimate"] == 2
    assert stats["samples"] == 3 and stats["aspect"] == "landscape"
    assert sheet["image_url"]["url"].startswith("data:image/jpeg;base64,")

    def stop():
        raise RuntimeError("cancel")

    with pytest.raises(RuntimeError, match="cancel"):
        inspect_track(data.getvalue(), stop)
    with pytest.raises(ValueError):
        inspect_track(b"#EXTM3U", lambda: None)


@pytest.mark.parametrize("color", ["black", "white"])
def test_brand_card_preserves_contrast_and_safe_margins(color):
    data = io.BytesIO()
    Image.new("RGB", (180, 36), color).save(data, "PNG")
    card = Image.open(io.BytesIO(brand_card(data.getvalue(), "landscape")))
    assert card.size == (1920, 1080)
    assert abs(card.getpixel((960, 540))[0] - card.getpixel((0, 0))[0]) > 200


def test_reference_montage_uses_new_unique_takes_and_one_real_logo():
    measured = {"median_shot_seconds": 2.4, "pulse_bpm_estimate": 122}
    for sec in (5, 10, 30, 60, 180, 600):
        frames, end = rhythm(measured, sec, True)
        assert sum(frames) + end == sec * 30 and len(frames) <= 59
        assert min(frames) >= 30 and max(frames) <= 2700

    async def consume(_session, _run, messages, _database):
        n = json.loads(messages[-1]["content"])["shots_required"]
        return json.dumps(
            dict(
                title="Fjord",
                concept="launch",
                look="morning light",
                score="piano",
                shots=[f"Close-up of boat {i} on water" for i in range(n)],
            )
        )

    logo = str(uuid4())
    frozen = dict(
        options={"duration_seconds": 20, "audio": "music", "aspect": "landscape"},
        reference_profile=measured,
        brand_card=logo,
        brief="boat launch",
        project_snapshot={},
    )
    plan = asyncio.run(direct(SimpleNamespace(consume=consume), None, None, None, frozen))
    assert plan.frames == 600 and plan.music_brief.startswith("122 BPM")
    assert str(plan.scenes[-1].source_artifact_id) == logo
    assert all(shot.visual_kind == "video" and not shot.reference_artifact_ids for shot in plan.scenes[:-1])


def test_adaptive_source_uses_one_extraction_and_bounds_optional_audio(monkeypatch):
    from app.source_media import MAX_COMPANION_AUDIO, PublicMedia
    from yt_dlp.extractor.youtube import YoutubeIE

    extracted, reads = [], []

    def extract(self, url):
        extracted.append(url)
        audio = {"vcodec": "none", "acodec": "aac", "ext": "m4a"}
        return {
            "formats": [
                dict(
                    url="https://media.example.org/film", vcodec="avc1", height=360, acodec="none", ext="mp4"
                ),
                dict(audio, url="https://media.example.org/track"),
                dict(audio, url="https://media.example.org/large", filesize=MAX_COMPANION_AUDIO + 1, abr=400),
                dict(audio, url="http://127.0.0.1/audio", abr=300),
            ]
        }

    def read(self, url, *, headers, limit=None):
        reads.append((url, limit))
        return url, {}, b"data"

    monkeypatch.setattr(YoutubeIE, "extract", extract)
    monkeypatch.setattr(PublicMedia, "read", read)
    reader = PublicMedia(lambda: None)
    source = "https://youtu.be/abcdefghijk"
    assert reader.download(source, picture=True, player_allowed=True) == b"data"
    assert reader.companion_audio() == b"data"
    assert reader.companion_audio() is None
    assert extracted == [source]
    assert reads == [
        ("https://media.example.org/film", None),
        ("https://media.example.org/track", MAX_COMPANION_AUDIO),
    ]


def test_pulse_measures_repeated_attacks_and_abstains_on_silence(monkeypatch):
    import wave

    import numpy as np
    from app import studio_reference_media as media

    def track(*args, **kwargs):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as target:
            target.setparams((1, 2, 16000, 0, "NONE", ""))
            target.writeframes(samples.tobytes())
        return buf.getvalue()

    monkeypatch.setattr(media, "extract_audio", track)
    samples = np.zeros(16000 * 12, dtype="<i2")
    assert media.pulse(b"", lambda: None) is None
    samples[::8000] = 16000
    assert media.pulse(b"", lambda: None) == 120


def test_pacing_tracks_fast_and_slow_passages_without_duration_drift():
    profile = {"median_shot_seconds": 3, "pace_seconds": [8, 1, 1, 5], "pulse_bpm_estimate": 120}
    frames, card = rhythm(profile, 15, True)
    assert card == 90 and sum(frames) == 360
    assert frames[0] > frames[1] and frames[-1] > frames[-2]
    assert all(f % 15 == 0 for f in frames)
    for bpm in (67, 117, 200):
        for seconds in range(5, 601):
            frames, card = rhythm(dict(profile, pulse_bpm_estimate=bpm), seconds, True)
            assert all(30 <= f <= 2700 for f in frames)
            assert sum(frames) + card == seconds * 30


def test_review_prioritizes_two_defects_and_retains_original_on_uncertainty():
    from app.studio_schema import Shot
    from app.studio_take_review import TakeReviewExecutor, apply_review, review_needed

    plan = SimpleNamespace(
        scenes=[
            Shot(purpose="Ocean", visual_brief="A cresting wave", visual_kind="video", duration_frames=90)
        ]
    )
    root = SimpleNamespace(parameters={"review_montage": True, "request": {"bindings": [{}]}})
    state = {"bindings": {str(i): f"old-{i}" for i in range(5)}}
    assert not review_needed(root, state, plan)
    root.parameters["request"] = {}
    assert review_needed(root, state, plan)

    def review(data):
        return SimpleNamespace(
            status="succeeded", executor_type=TakeReviewExecutor.name, metadata_json={"review": data}
        )

    def issue(severity):
        return dict(
            severity=severity,
            evidence="The horizon splits",
            alternate="A calmer wave moving toward the shoreline.",
        )

    apply_review(
        state,
        review(
            {"0": None, "1": issue("major"), "2": issue("minor"), "3": issue("major"), "4": issue("severe")}
        ),
    )
    assert list(state["retakes"]) == ["4", "1"]
    assert state["bindings"] == {"0": "old-0", "2": "old-2", "3": "old-3"}
    state["bindings"].update({"4": "new-4", "1": "new-1"})
    apply_review(state, review({"4": None, "1": dict(prefer="bottom", evidence="Only one horizon")}))
    assert state["bindings"]["4"] == "old-4" and state["bindings"]["1"] == "new-1"
    assert not review_needed(root, state, plan)
    with pytest.raises(ValueError, match="repeated"):
        apply_review(state, review({}))


def test_montage_accepts_nearby_cut_count_without_authorizing_generated_sources():
    logo = str(uuid4())
    data = dict(
        title="Dunes",
        concept="Tour the coast",
        look="Warm light " * 30,
        score="Short orchestral notes " * 24,
        shots=[
            dict(description=f"Sailboat by pier {i}", source_artifact_id=str(uuid4()), duration_frames=1)
            for i in range(9)
        ],
        narration="not requested",
        brand_card=str(uuid4()),
    )

    async def consume(_session, _run, messages, _database):
        assert json.loads(messages[-1]["content"])["shots_required"] == 10
        return json.dumps(data)

    frozen = dict(
        options={"duration_seconds": 30, "audio": "music", "aspect": "landscape"},
        reference_profile={"median_shot_seconds": 2.7, "pulse_bpm_estimate": 125},
        brand_card=logo,
        brief="Sailing trip",
        project_snapshot={},
    )
    plan = asyncio.run(direct(SimpleNamespace(consume=consume), None, None, None, frozen))
    assert len(plan.scenes) == 10 and plan.frames == 900
    assert plan.scenes[-1].duration_frames == 90 and str(plan.scenes[-1].source_artifact_id) == logo
    assert all(
        not s.source_artifact_id and not s.narration and s.duration_frames >= 30 for s in plan.scenes[:-1]
    )


@pytest.mark.parametrize("repair", [True, False])
def test_montage_reports_exact_validation_and_bounds_repair(monkeypatch, repair):
    from app import studio_montage as montage

    events = []
    monkeypatch.setattr(montage, "append_event", lambda s, r, t, p: events.append(p))

    async def database(fn):
        return fn()

    async def consume(_session, _run, messages, _database):
        if events:
            assert "duplicates" in messages[-1]["content"]
        return json.dumps(
            dict(
                title="Fjord",
                concept="A voyage",
                look="Dusk",
                shots=["A wide sea view", "A cresting wave" if repair and events else "a WIDE  sea view"],
            )
        )

    frozen = dict(
        options={"duration_seconds": 6, "audio": "silent", "aspect": "landscape"},
        reference_profile={"median_shot_seconds": 3},
        brand_card=None,
        brief="Sailing trip",
        project_snapshot={},
    )
    run = SimpleNamespace(id="plan", metadata_json={})
    task = direct(SimpleNamespace(consume=consume), None, run, database, frozen)
    if repair:
        assert asyncio.run(task).frames == 180
        assert len(events) == 1 and not run.metadata_json
    else:
        with pytest.raises(ValueError, match="duplicates"):
            asyncio.run(task)
        assert len(events) == 3 and run.metadata_json["studio_planning_exhausted"]


def test_independent_face_review_is_blind_to_brief_and_prioritizes_deformed_faces(monkeypatch):
    from app import studio_take_review as review

    monkeypatch.setattr(review, "sheet", lambda *a: ("strip", "detail"))
    calls = []

    async def infer(session, run, messages):
        text, image = messages[0]["content"]
        calls.append(image)
        assert image == "detail" and "Intended" not in text["text"]
        return json.dumps(
            dict(
                evidence="The second subject has three mouths",
                verdict="deformed",
                alternate="One subject framed from behind, facing the ocean.",
            )
        )

    monkeypatch.setattr(review, "infer", infer)
    shot = SimpleNamespace(duration_frames=30, purpose="Three people")
    verdict = review.evaluate(None, None, shot, [dict(size_bytes=1)], lambda force: None)
    assert calls == ["detail"]
    assert verdict["severity"] == "severe"
    issue = review.Check(
        severity="severe",
        alternate="An alternative top down view",
        evidence="The boat floats above the water",
    )
    assert list(
        review.select_retakes({"0": issue, "1": issue, "2": review.Check.model_validate(verdict)})
    ) == ["2", "0"]
