from pathlib import Path

import pytest
from app.assistant_controller import controller_results
from app.models import Conversation, Run
from app.studio_assistant import child_tasks
from app.studio_assistant_contract import StudioIntent
from app.studio_caption_track import blocks, cues, sidecar
from app.studio_conversation import material_catalog
from app.studio_subtitles import read_translation
from sqlalchemy import select
from test_studio_assistant import accounts as accounts
from test_studio_assistant import advance, owned, submit
from test_studio_assistant import director as director
from test_studio_assistant import generators as generators
from test_studio_assistant import movie as movie
from test_studio_assistant import private_app as private_app
from test_studio_assistant import ready as ready


def test_caption_bounds_and_keys():
    for text in ["A short line.", "Repeated phrase. " * 14, "字" * 252, "Zażółć <b> & tekst"]:
        phrases = list(blocks(text))
        assert "".join(text.split()) == "".join("".join(phrases).split())
        assert all(len(line) <= 41 for phrase in phrases for line in phrase.splitlines())
        track = list(cues([(300, 16000, "source")], [text]))
        assert track[0][0] == 300 and track[-1][1] == 16000
        assert all(a[1] == b[0] for a, b in zip(track, track[1:]))
    assert "00:00:00.300" in sidecar(track, vtt=True) and "&lt;b&gt;" in sidecar(track, vtt=True)
    assert "00:00:00,300" in sidecar(track)
    assert read_translation('{"2":"b","1":"a"}', ["1", "2"]) == ["a", "b"]
    with pytest.raises(ValueError):
        read_translation('{"2":"wrong"}', ["1"])


@pytest.mark.parametrize(
    "extra",
    [
        {"refresh_audio": True},
        {"subtitle_language": "../fr"},
        {"source_material": None},
        {"duration_seconds": 200},
    ],
)
def test_subtitles_do_not_authorize_reproduction(extra):
    with pytest.raises(ValueError):
        StudioIntent.model_validate(
            {"source_material": "sample", "subtitles_only": True, "subtitle_language": "fr", **extra}
        )


def test_add_another_language_without_new_production(accounts, director, movie, monkeypatch):
    _, alice, bob = accounts

    def fake_mux(stream, destination, language, track):
        assert stream.read() and track and language in {"es", "fr"}
        Path(destination).write_bytes(b"synthetic remux")

    monkeypatch.setattr("app.studio_subtitles.mux", fake_mux)
    director["studio"].update(audio="voice", subtitle_language="es")
    result = submit(alice, "Create a narrated film with Spanish subtitles")
    for language in ("es", "fr"):
        advance(movie)
        with owned(alice) as db:
            root = db.get(Run, result["run"]["id"])
            assert root.status == "succeeded", [
                (r.executor_type, r.status, r.error_message) for r in db.scalars(select(Run))
            ]
            step = root.metadata_json["controller_steps"][0]
            wrapper = db.get(Run, step["run_id"])
            children = child_tasks(db, wrapper)
            assert [k for k, _ in children] == (
                ["plan", "production", "subtitles"] if language == "es" else ["subtitles"]
            )
            (video,) = controller_results(db, root)["artifacts"]
            assert video["metadata"]["subtitle_language"] == language
            catalog = material_catalog(
                db, owner_id=root.owner_id, conversation_id=root.conversation_id, location="local"
            )
            alias, source = next(iter(catalog.items()))
            assert video["metadata"]["clean_video_id"] == source["export_artifact_id"] != video["id"]
            conversation = root.conversation_id
            version = db.get(Conversation, conversation).settings_version
        assert bob.get("/api/artifacts/" + video["metadata"]["vtt_id"] + "/file").status_code == 404
        assert alice.get("/api/artifacts/" + video["metadata"]["vtt_id"] + "/file").text.startswith("WEBVTT")
        if language == "es":
            director["outcome"] = {"source_inputs": ["previous:video:1"]}
            director["studio"] = dict(
                source_material=alias,
                project_resolution="inherit",
                subtitle_language="fr",
                subtitles_only=True,
            )
            result = submit(
                alice,
                "Keep the edit and add French subtitles",
                conversation_id=conversation,
                selection=None,
                expected_settings_version=version,
            )
    assert len(director["plans"]) == 1


def test_mux_keeps_each_media_packet_and_adds_selectable_utf8(tmp_path):
    import av
    import numpy as np
    from app.studio_caption_track import mux

    raw = tmp_path / "input.mp4"
    out = tmp_path / "output.mp4"
    with av.open(str(raw), "w") as w:
        video = w.add_stream("mpeg4", rate=30)
        video.width = video.height = 32
        audio = w.add_stream("aac", rate=48000)
        audio.layout = "mono"
        for i in range(30):
            image = av.VideoFrame.from_ndarray(np.full((32, 32, 3), i, dtype="uint8"), format="rgb24")
            image.pts = i
            w.mux(video.encode(image))
            frame = av.AudioFrame.from_ndarray(
                np.zeros((1, 1600), dtype="float32"), format="fltp", layout="mono"
            )
            frame.sample_rate = 48000
            frame.pts = i * 1600
            w.mux(audio.encode(frame))
        w.mux(video.encode())
        w.mux(audio.encode())
    with raw.open("rb") as stream:
        mux(stream, str(out), "pl", [(50, 420, "Zażółć"), (600, 930, "Druga linia")])

    def packets(path):
        with av.open(str(path)) as src:
            if path == out:
                (sub,) = src.streams.subtitles
                assert sub.metadata["language"] == "pol" and sub.disposition & 1
            by_type = {"video": [], "audio": [], "subtitle": []}
            for p in src.demux():
                if p.dts is not None:
                    by_type[p.stream.type].append(bytes(p))
            return by_type

    before, after = packets(raw), packets(out)
    assert [b[2:].decode() for b in after.pop("subtitle") if len(b) > 2] == ["Zażółć", "Druga linia"]
    assert before["video"] == after["video"] and before["audio"] == after["audio"]


def test_proofreading_is_a_bounded_edit_of_known_cues():
    import asyncio

    from app.studio_subtitles import StudioSubtitles

    class Editor:
        async def consume(self, *args, **kwargs):
            return self.response

    editor = Editor()

    def check(response):
        editor.response = response
        return asyncio.run(
            StudioSubtitles.polish(editor, None, None, None, "it", {"1": "One", "2": "Two"}, ["Uno", "Due"])
        )

    assert check('{"1":"Una"}') == ["Una", "Due"]
    assert check('{"3":"Tre"}') == ["Uno", "Due"]
    assert check('{"1":""}') == ["Uno", "Due"]


def test_diagram_revisions_need_a_locked_source_and_do_not_mix_with_subtitle_only():
    fields = dict(source_material="sample", diagram_revision=True, subtitle_language="fr")
    assert StudioIntent.model_validate(fields).project_resolution == "inherit"
    for extra in (
        dict(refresh_audio=True),
        dict(refresh_visuals=True),
        dict(subtitles_only=True),
        dict(source_material=None),
    ):
        with pytest.raises(ValueError):
            StudioIntent.model_validate({**fields, **extra})


def test_incomplete_caption_batch_retries_and_optional_review_keeps_complete_draft(monkeypatch):
    import asyncio
    import json
    from types import SimpleNamespace

    from app.local_provider import CompletionLimitReached
    from app.studio_subtitles import StudioSubtitles

    engine = StudioSubtitles()
    calls = []

    async def consume(session, run, messages, database, **kw):
        calls.append(json.loads(messages[-1]["content"]))
        if len(calls) == 1 or "lines" in calls[-1]:
            raise CompletionLimitReached("too long")
        return json.dumps({k: "Przykład" for k in calls[-1]})

    async def database(action):
        return action()

    monkeypatch.setattr("app.studio_subtitles.append_event", lambda *args: None)
    monkeypatch.setattr(engine, "consume", consume)
    run = SimpleNamespace(id="test", parameters={"subtitle_language": "pl"})
    track = asyncio.run(
        engine.translate(None, run, database, [(n * 1000, n * 1000 + 700, "Example") for n in range(13)])
    )
    assert len(track) == 13 and all(cue[-1] == "Przykład" for cue in track)
    assert len(calls) == 5 and calls[0] == calls[1] and calls[3] == {"13": "Example"}
