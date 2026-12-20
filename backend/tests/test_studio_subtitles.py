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
