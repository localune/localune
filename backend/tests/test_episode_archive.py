"""No remote service, accelerator or installed model is required."""

import asyncio
import io
from types import SimpleNamespace

import av
import numpy as np
import pytest
from app.episode_archive import guarded, matches, public_subjects, select_stock
from app.episode_catalog import Budget, Candidate, allowed, commons, nasa, openverse
from app.episode_cut import Cue, framed
from app.episode_review import approved, place
from app.episode_stock import best_window, motion, photograph
from app.run_transactions import RunStopped
from PIL import Image


def photo():
    buf = io.BytesIO()
    image = Image.fromarray(np.random.default_rng(42).integers(0, 255, (90, 160), dtype=np.uint8))
    image.resize((1280, 720)).save(buf, "JPEG")
    return buf.getvalue()


def test_only_public_phrases_and_approved_fixed_hosts():
    pages = [{"text": "The water wheel turning very slowly."}, {"text": "An iron bearing."}]
    assert public_subjects(
        ["private note", "water wheel", "bearing wheel", "Iron bearing", "slowly an"], pages
    ) == ["water wheel", "iron bearing"]
    valid = "https://images-assets.nasa.gov/video/name/name~medium.mp4"
    assert allowed(valid)
    for uri in [
        valid + "?other",
        valid.replace("https:", "http:"),
        valid.replace("name/", "../"),
        valid.replace(".gov/", ".gov@localhost/"),
        "file:///tmp/not-an-asset",
        "https://images-assets.nasa.gov.evil.test/video/a/a.mp4",
        "https://upload.wikimedia.org/wikipedia/commons/1/12/%2f.jpg",
    ]:
        assert not allowed(uri)
        assert not asyncio.run(Budget().get(uri))
    assert not allowed("https://images-api.nasa.gov/search?q=text")
    assert allowed("https://images-api.nasa.gov/search?q=text", True)
    assert not allowed("https://images-api.nasa.gov/private?q=text", True)


def test_decline_attributed_media_and_unsupported_rights():
    data = dict(title="A water wheel", description="Test film", media_type="video", nasa_id="GSFC_001")
    assert len(list(nasa(dict(collection=dict(items=[dict(data=[data])]))))) == 1
    data["description"] = "Footage courtesy of an independent filmmaker"
    assert not list(nasa(dict(collection=dict(items=[dict(data=[data])]))))
    assert not list(openverse({"results": [{"mature": False, "license": "by-nc"}]}))
    info = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/a9/Wheel.webm",
        "size": 8,
        "extmetadata": {"LicenseShortName": {"value": "CC BY-SA"}},
    }
    assert not list(commons({"query": {"pages": {"6": {"imageinfo": [info]}}}}))


def test_untrusted_edit_list_requires_real_line_and_subject():
    part = {"beats": [{"line": "A water wheel spins.", "shot": "A turning wheel"}]}
    stock = [Candidate("a", name, "", "", "", "", True, ()) for name in ("wheel", "bridge")]
    rows = [
        dict(scene=True, choices=[0], phrase="wheel"),
        dict(scene=0, choices=[0], phrase="bridges"),
        dict(scene=0, choices=[1, False, -1]),
        dict(scene=0, choices=[1, 0, 9], phrase="wheel spins"),
    ]
    assert matches(part, rows, stock) == {0: (0.5, "wheel spins", [0])}


def test_frame_checks_and_archive_board():
    with pytest.raises(ValueError, match="motion"):
        best_window([(i / 5, np.ones((80, 128))) for i in range(24)])
    take = photograph(photo())
    with Image.open(io.BytesIO(take.data)) as image:
        assert not image.getexif()
        assert framed(image, (1080, 1920), 3, 60).size == (1080, 1920)
    with pytest.raises(ValueError):
        motion(b"not an mp4")
    if "libx264" not in av.codecs_available:
        pytest.skip("Synthetic h264 encoder unavailable")
    out = io.BytesIO()
    with av.open(out, "w", format="mp4") as c:
        v = c.add_stream("libx264", rate=24)
        v.width, v.height = 848, 480
        base = np.asarray(Image.open(io.BytesIO(take.data)).convert("RGB").resize((848, 480)))
        for i in range(88):
            f = av.VideoFrame.from_ndarray(np.roll(base, i * 2, axis=1), format="rgb24")
            f.pts = i
            for packet in v.encode(f):
                c.mux(packet)
        for packet in v.encode(None):
            c.mux(packet)
    clip = motion(out.getvalue())
    with av.open(io.BytesIO(clip.data)) as c:
        assert len(c.streams) == 1 and c.streams.video[0].average_rate == 30
        assert sum(1 for _ in c.decode(video=0)) == clip.frames >= 60


def test_catalog_deduplication_across_formats_and_cancellation(monkeypatch):
    from app import episode_archive

    calls = []

    async def lookup(budget, k, q):
        assert q == "water wheel"
        return [
            Candidate(k, "Water wheel", "", "first", "", "", False, ("one",)),
            Candidate(k, "Water wheel", "", "second", "", "", False, ("two",)),
        ]

    async def get(self, url):
        calls.append(url)
        return photo()

    async def ask(prompt, packet, limit):
        if "catalog" in packet:
            return dict(edits=[dict(scene=0, phrase="water wheel", choices=[0, 1])])
        return dict(subjects=["water wheel", "sensitive text"])

    async def check():
        pass

    async def stop():
        raise RunStopped()

    async def store(take, info):
        return "key"

    state = {}

    async def save(stage, **values):
        state.update(values)

    monkeypatch.setattr(episode_archive, "lookup", lookup)
    monkeypatch.setattr(Budget, "get", get)
    part = dict(title="Wheel", beats=[dict(line="Water wheel", shot="Look at this wheel")])
    asyncio.run(select_stock(ask, save, [part, part], [{"text": "The water wheel."}], check, store))
    assert calls == ["one", "two"] and len(state["archive"]) == 1
    assert state["archive_rejections"] == 1
    with pytest.raises(RunStopped):
        asyncio.run(guarded(check(), stop))


def test_measured_clock_resets_for_shorts_and_review_is_fenced():
    def cue(part, frames, first=True, presenter=False):
        return Cue(part, first, frames, "Desk", "Wheel", "action", [], "cut", [], presenter)

    rows = [
        dict(part=i, scene=0, provider="Example", frames=96, position=0.5, artifact_id=str(i))
        for i in range(4)
    ]
    cuts = [[cue(0, 120), cue(0, 43, False), cue(1, 151)], [cue(2, 81)], [cue(3, 60, presenter=True)]]
    result = place(cuts, rows)
    assert [r["cut"] for r in result] == [0, 0, 1]
    assert 163 <= result[1]["start"] < 163 + 151 and result[2]["start"] + result[2]["frames"] <= 81
    root = SimpleNamespace(id="root", owner_id=2, task_id=1, metadata_json={"archive_review": "check"})
    editor = SimpleNamespace(metadata_json={"archive": rows})
    job = SimpleNamespace(
        executor_type="studio_archive_review",
        owner_id=2,
        task_id=1,
        parent_run_id="root",
        status="succeeded",
        metadata_json={"verdicts": {"0": {"suitable": False}, "1": {"suitable": True}}},
    )
    session = SimpleNamespace(get=lambda *_: job)
    assert [r["part"] for r in approved(session, root, editor)] == [1]
    job.owner_id = 3
    with pytest.raises(ValueError, match="review"):
        approved(session, root, editor)


def test_blind_inspection_and_independent_matching():
    from app.episode_review import Match, Screen, inspect

    def classify(content, prompt, schema):
        assert schema is Screen and "water wheel" not in prompt
        return Screen(observation="A video of the wheel", classification=content, framing="wide")

    row = {"title": "water wheel"}
    for obstruction in ("text", "screen", "people", "defect", "unsure"):
        assert not inspect(obstruction, row, "water wheel", classify)["suitable"]
    for judgment in ("direct", "illustration", "conflict", "unrelated", "obstructed", "unsure", None):

        def review(content, prompt, schema, decision=judgment):
            if schema is Screen:
                return classify(content, prompt, schema)
            assert "water wheel" in prompt
            return (
                Match(observation="physical detail", classification=decision, framing="wide")
                if decision
                else None
            )

        assert inspect("clean", row, "water wheel", review)["suitable"] == (
            judgment in ("direct", "illustration")
        )


def test_no_unchecked_archive_and_at_most_one_per_scene():
    records = [dict(artifact_id=i, frames=90 if i == 2 else 0, part=0, scene=1) for i in range(3)]
    editor = SimpleNamespace(metadata_json={"archive": records})
    root = SimpleNamespace(id="root", owner_id=2, task_id=1, metadata_json={})
    assert approved(None, root, editor) == []
    root.metadata_json["archive_review"] = "job"
    job = SimpleNamespace(
        executor_type="studio_archive_review",
        owner_id=2,
        task_id=1,
        parent_run_id="root",
        status="succeeded",
        metadata_json={
            "verdicts": {
                0: dict(suitable=False),
                1: dict(suitable=True, verdict="direct"),
                2: dict(suitable=True, verdict="illustration"),
            }
        },
    )
    session = SimpleNamespace(get=lambda *_: job)
    assert [r["artifact_id"] for r in approved(session, root, editor)] == [1]
    job.metadata_json["verdicts"][2]["verdict"] = "direct"
    assert [r["artifact_id"] for r in approved(session, root, editor)] == [2]


def test_thumbnail_selects_negative_space_and_keeps_complete_headline():
    from app.episode_cover import composition, headline_rows

    dark = Image.new("RGB", (240, 135), "black")
    subject = dark.copy()
    subject.paste(Image.open(io.BytesIO(photo())).convert("RGB").resize((100, 135)), (140, 0))
    score, left = composition(subject)
    assert score > composition(dark)[0] and left
    assert not composition(subject.transpose(Image.Transpose.FLIP_LEFT_RIGHT))[1]
    text = "A journey through the fog"
    rows, size = headline_rows(text)
    assert 1 <= len(rows) <= 3 and size > 100 and " ".join(rows) == text.upper()


def test_unrelated_visual_observations_cannot_support_a_generic_insert():
    from app.episode_review import visible_anchor

    assert not visible_anchor(
        "Three frames showing blurry yellow stems over a dark background",
        "A yellow light flashed over the station.",
        "A close shot of the light.",
        "The station",
    )
    assert visible_anchor(
        "Aerial view of glaciers", "The glacier moved quickly.", "Wide shot", "An aerial shot"
    ) == ["glacier"]
    assert visible_anchor(
        "Two steam trains", "It took five days.", "A train crossing a bridge", "Historical train"
    ) == ["train"]


def test_generated_motion_fills_gaps_without_covering_the_presenter():
    from app.episode_direction import moving_indices

    beats = [dict(line="An object in motion.", treatment="action") for _ in range(18)]
    picks = moving_indices(beats, False, {0, 8, 17}, fill_gaps=True)
    assert len(picks) == 5 and not picks.intersection({0, 8, 17})
    assert len(moving_indices(beats[:8], True, fill_gaps=True)) == 3
