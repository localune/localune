import base64
import io
import random

import pytest
from app.api import app
from app.db import control_session_factory
from app.models import Run, Task
from fastapi import HTTPException
from PIL import Image
from test_account_private_api import accounts as accounts
from test_account_private_api import private_app as private_app
from test_audio import audio_bridge as audio_bridge
from test_audio import reference as speech_reference
from test_effects import sound_bridge, source_video  # noqa: F401
from test_image_models import registered
from test_mcp_credentials import PASSWORD, SETTINGS, browser, issue
from test_svi_models import install as install_svi
from test_svi_models import prepared as prepared


def test_get_capabilities_can_check_only_one_granted_runtime(monkeypatch):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient, RunnerUnavailable
    from sqlalchemy import func, select

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["images"])
    calls = []
    outcome = {"available": True, "backend": "photo_pipe", "private_path": "/synthetic/private-runtime"}

    def probe(runner, method, path):
        calls.append((runner.timeout, method, path))
        if outcome is None:
            raise RunnerUnavailable("Synthetic private endpoint path")
        return outcome

    monkeypatch.setattr(RunnerClient, "request", probe)
    tool = TOOLS["get_capabilities"]
    with integration_session(app, grant["token"]) as (session, control, identity):
        overview, _ = tool.handler(session, control, identity, tool.arguments(), None)
        assert overview["readiness"]["runtime_checks"] == ["image", "krea2"]
        assert calls == []
        with pytest.raises(HTTPException) as denied:
            tool.handler(session, control, identity, tool.arguments(check_runtime="video"), None)
        assert denied.value.status_code == 403 and calls == []

        def status():
            checked, _ = tool.handler(session, control, identity, tool.arguments(check_runtime="image"), None)
            assert "private-runtime" not in str(checked)
            return checked["readiness"]["runtime_observation"]

        assert status() == {"runtime": "image", "status": "available"}
        outcome = {"available": False}
        assert status() == {"runtime": "image", "status": "unavailable"}
        outcome = None
        assert status() == {"runtime": "image", "status": "unknown"}
        assert calls == [(2.0, "GET", "/v1/photo/capabilities")] * 3
        assert session.scalar(select(func.count()).select_from(Run)) == 0


@pytest.mark.parametrize(
    ("variant", "formats"),
    [
        ("configured", []),
        ("landscape", [(1280, 704, 81)]),
        ("qualified", [(1280, 704, 121), (704, 1280, 81)]),
        ("incomplete-binding", None),
        ("no-compatible-gpu", None),
        ("bounded-unavailable", None),
        ("invalid-memory-profiles", None),
        ("missing-observation", None),
        ("invalid-native-window", None),
    ],
)
def test_managed_video_readiness_matches_clip_and_film_submission(monkeypatch, variant, formats):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from sqlalchemy import func, select

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["video"])
    bounded = {"id": "bounded_11g", "available": True, "ram_mib": 11264}
    report = {
        "available": True,
        "configuration_source": "managed",
        "managed_runtime": {
            "profile": "wan22-5b-linux-x86-64-python312-v1",
            "manifest_sha256": "a" * 64,
            "environment_id": "b" * 64,
        },
        "eligible_gpu_indices": [7],
        "memory_estimate_mib": 16384,
        "memory_profiles": [bounded],
        "profile_observation": {
            key: {"size_bytes": 1, "mtime": 1.0} for key in ("wan_model", "wan_text_encoder", "wan_vae")
        },
        "continuation_frames": [1, 17],
        "private_path": "/synthetic/private-runtime",
    }
    changes = {
        "configured": {"configuration_source": "configured"},
        "incomplete-binding": {"managed_runtime": {"manifest_sha256": "wrong"}},
        "no-compatible-gpu": {"eligible_gpu_indices": []},
        "bounded-unavailable": {"memory_profiles": [{**bounded, "available": False}]},
        "invalid-memory-profiles": {"memory_profiles": None},
        "missing-observation": {"profile_observation": None},
    }
    if variant in {"qualified", "invalid-native-window"}:
        bounded["resolutions"] = [{"width": 704, "height": 1280}]
        bounded["native_windows"] = [
            {"width": 1280, "height": 704, "frames": 121 if variant == "qualified" else 120}
        ]
    report.update(changes.get(variant, {}))
    calls = []

    def probe(runner, method, path):
        calls.append((runner.timeout, method, path))
        if path == "/v1/hardware":
            return {"memory": {"available_mib": 30000}}
        assert path == "/v1/video/capabilities" and method == "GET"
        return report

    monkeypatch.setattr(RunnerClient, "request", probe)
    capability = TOOLS["get_capabilities"]
    with integration_session(app, grant["token"]) as (session, control, identity):
        result, _ = capability.handler(
            session, control, identity, capability.arguments(check_runtime="video"), None
        )
        expected = {"runtime": "video", "status": "unavailable" if formats is None else "available"}
        if formats:
            expected["managed_settings"] = {
                "memory_profile": "bounded_11g",
                "minimum_steps": 20,
                "resolutions": [
                    {"width": width, "height": height, "maximum_native_frames": frames}
                    for width, height, frames in formats
                ],
            }
        assert result["readiness"]["runtime_observation"] == expected
        assert calls == [(2.0, "GET", "/v1/video/capabilities")]
        assert "private-runtime" not in str(result) and "environment_id" not in str(result)
        assert session.scalar(select(func.count()).select_from(Run)) == 0

    video = TOOLS["generate_video"]

    def submit(options):
        with integration_session(app, grant["token"], write=True) as (session, control, identity):
            args = video.arguments(prompt="A quiet lake", **options)
            accepted, _ = video.handler(session, control, identity, args, None)
            assert accepted["status"] == "queued"
            if "duration_seconds" in options:
                plan = session.get(Task, accepted["task_id"]).metadata_json["media_plan"]
                assert plan["timing"]["target_frames"] == 240
                assert max(segment["generated_frames"] for segment in plan["timing"]["segments"]) == (
                    formats[0][2] if formats else 81
                )
                if formats:
                    assert plan["managed_runtime"] == report["managed_runtime"]
            else:
                [run_id] = accepted["run_ids"]
                run = session.get(Run, run_id)
                assert run.parameters["frames"] == options["frames"]
                if formats:
                    assert run.parameters["memory_profile"] == "bounded_11g"
                    assert run.parameters["managed_runtime"] == report["managed_runtime"]

    if formats is None:
        for options in ({"frames": 49}, {"duration_seconds": 10}):
            with pytest.raises(HTTPException) as rejected:
                submit(options)
            assert rejected.value.status_code == 409
        with control_session_factory()() as session:
            assert session.scalar(select(func.count()).select_from(Run)) == 0
            assert session.scalar(select(func.count()).select_from(Task)) == 0
    else:
        for width, height, frames in formats or [(1280, 704, 81)]:
            submit({"width": width, "height": height, "frames": frames})
        submit({"duration_seconds": 10})


@pytest.mark.parametrize(
    ("runtime", "changes", "status", "rejection"),
    [
        pytest.param("music", {}, "available", None, id="music-ready"),
        pytest.param("music", {"max_seconds": 900}, "available", None, id="music-duration-cap"),
        pytest.param("music", {"profile_sha256": "wrong"}, "unavailable", 409, id="music-profile"),
        pytest.param("music", {"max_seconds": 9}, "unavailable", 422, id="music-duration"),
        pytest.param("music", {"runtime_manifest_sha256": ""}, "unavailable", 409, id="music-manifest"),
        pytest.param("music", {"eligible_gpu_indices": 7}, "unavailable", 409, id="music-gpus"),
        pytest.param(
            "music", {"available": False, "readiness": "checking"}, "unknown", 409, id="music-checking"
        ),
        pytest.param("sound_effects", {}, "available", None, id="effects-ready"),
        pytest.param("sound_effects", {"observation": ""}, "unavailable", 409, id="effects-observation"),
        pytest.param("sound_effects", {"source_revision": None}, "unavailable", 409, id="effects-revision"),
        pytest.param(
            "sound_effects", {"environment_id": "bad"}, "unavailable", 409, id="effects-environment"
        ),
        pytest.param("sound_effects", {"eligible_gpu_indices": []}, "unavailable", 409, id="effects-gpus"),
    ],
)
def test_default_audio_readiness_matches_submission(monkeypatch, runtime, changes, status, rejection):
    from app import effects, music
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from sqlalchemy import func, select

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["audio", "video", "artifacts"])
    report = {
        "available": True,
        "configuration_source": "managed",
        "eligible_gpu_indices": [7],
        "private_model_path": "/synthetic/private-runtime",
    }
    if runtime == "music":
        report.update(profile_sha256=music.PROFILE_SHA256, runtime_manifest_sha256="b" * 64, max_seconds=90)
        endpoint = "/v1/music/capabilities"
        tool = TOOLS["generate_music"]
        options = {"caption": "Quiet piano", "duration_seconds": 10}
        executor = "ace_step_music"
    else:
        report.update(
            profile=effects.PROFILE,
            ram_mib=effects.RAM_MIB,
            vram_mib=effects.VRAM_MIB,
            observation="a" * 64,
            environment_id="c" * 64,
            model="large_44k_v2",
            model_revision="d" * 40,
            source_revision="e" * 40,
        )
        endpoint = "/v1/audio/effects/capabilities"
        tool = TOOLS["generate_sound_effects"]
        options = {"prompt": "Wind through trees", "video_artifact_id": source_video(client)}
        executor = "mmaudio_effects"
    report.update(changes)
    calls = []

    def probe(runner, method, path):
        assert (method, path) == ("GET", endpoint)
        calls.append(runner.timeout)
        return report

    monkeypatch.setattr(RunnerClient, "request", probe)
    capability = TOOLS["get_capabilities"]
    with integration_session(app, grant["token"]) as (session, control, identity):
        initial = session.scalar(select(func.count()).select_from(Run))
        result, _ = capability.handler(
            session, control, identity, capability.arguments(check_runtime=runtime), None
        )
        expected = {"runtime": runtime, "status": status}
        if runtime == "music" and status == "available":
            expected["maximum_duration_seconds"] = min(report["max_seconds"], 600)
            options["duration_seconds"] = expected["maximum_duration_seconds"]
        assert result["readiness"]["runtime_observation"] == expected
        assert "private-runtime" not in str(result) and calls == [2.0]
        assert session.scalar(select(func.count()).select_from(Run)) == initial

    def submit():
        with integration_session(app, grant["token"], write=True) as (session, control, identity):
            result, _ = tool.handler(session, control, identity, tool.arguments(**options), None)
            [run_id] = result["run_ids"]
            assert result["status"] == "queued" and session.get(Run, run_id).executor_type == executor

    if rejection is None:
        submit()
    else:
        with pytest.raises(HTTPException) as error:
            submit()
        assert error.value.status_code == rejection
    with control_session_factory()() as session:
        assert session.scalar(select(func.count()).select_from(Run)) == initial + int(rejection is None)


@pytest.mark.parametrize(
    (
        "changes",
        "reference_allowed",
        "chatterbox_available",
        "status",
        "fish_status",
        "voice_sources",
        "can_submit",
    ),
    [
        pytest.param(
            {}, True, False, "available", "available", ["reference", "model"], True, id="fish-ready"
        ),
        pytest.param({}, False, False, "available", "available", ["model"], True, id="audio-only-generated"),
        pytest.param(
            {"voice_sources": []},
            True,
            False,
            "available",
            "available",
            ["reference"],
            False,
            id="legacy-runner",
        ),
        pytest.param(
            {"voice_sources": "model"},
            False,
            True,
            "unavailable",
            "unavailable",
            [],
            False,
            id="malformed-voice-sources",
        ),
        pytest.param(
            {"available": False, "readiness": "checking"},
            True,
            False,
            "unknown",
            "unknown",
            [],
            False,
            id="checking",
        ),
        pytest.param(
            {"observation": None},
            True,
            False,
            "unavailable",
            "unavailable",
            [],
            False,
            id="missing-observation",
        ),
        pytest.param(
            {"observation": "wrong"},
            True,
            True,
            "available",
            "unavailable",
            [],
            False,
            id="chatterbox-ready",
        ),
        pytest.param({"gpu_count": 1}, True, False, "unavailable", "unavailable", [], False, id="gpu-count"),
        pytest.param(
            {
                "environment_id": "b" * 64,
                "eligible_gpu_indices": [7, 9],
                "primary_gpu_indices": [7],
                "codec_gpu_indices": [9],
            },
            True,
            False,
            "available",
            "available",
            ["reference", "model"],
            True,
            id="managed",
        ),
        pytest.param(
            {
                "environment_id": "b" * 64,
                "eligible_gpu_indices": [7, 9],
                "primary_gpu_indices": [7],
                "codec_gpu_indices": [7],
            },
            True,
            False,
            "unavailable",
            "unavailable",
            [],
            False,
            id="invalid-managed-gpu-pair",
        ),
        pytest.param(
            {"environment_id": 1},
            True,
            False,
            "unavailable",
            "unavailable",
            [],
            False,
            id="invalid-managed-environment",
        ),
    ],
)
def test_expressive_speech_readiness_matches_generated_voice_submission(
    monkeypatch,
    changes,
    reference_allowed,
    chatterbox_available,
    status,
    fish_status,
    voice_sources,
    can_submit,
):
    from app.fish_speech import PROFILE, RAM_MIB
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from sqlalchemy import func, select

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    scopes = ["audio", "artifacts"] if reference_allowed else ["audio"]
    grant = issue(client, profile="custom", capabilities=scopes)
    report = {
        "available": chatterbox_available,
        "engines": {
            "fish_s2_pro": {
                "available": True,
                "profile": PROFILE,
                "gpu_count": 2,
                "ram_mib": RAM_MIB,
                "observation": "a" * 64,
                "voice_sources": ["reference", "model", "unknown"],
                "private_path": "/synthetic/private-runtime",
                **changes,
            }
        },
    }
    calls = []

    def probe(runner, method, path):
        assert (method, path) == ("GET", "/v1/audio/capabilities")
        calls.append(runner.timeout)
        return report

    monkeypatch.setattr(RunnerClient, "request", probe)
    capability = TOOLS["get_capabilities"]
    with integration_session(app, grant["token"]) as (session, control, identity):
        result, _ = capability.handler(
            session, control, identity, capability.arguments(check_runtime="speech"), None
        )
        expected = {"fish_s2_pro": {"status": fish_status, "voice_sources": voice_sources}}
        if reference_allowed:
            expected["chatterbox"] = {
                "status": "available" if chatterbox_available else "unavailable",
                "voice_sources": ["reference"] if chatterbox_available else [],
            }
        assert result["readiness"]["runtime_observation"] == {
            "runtime": "speech",
            "status": status,
            "engines": expected,
        }
        assert "private-runtime" not in str(result) and calls == [2.0]
        assert session.scalar(select(func.count()).select_from(Run)) == 0

    speech = TOOLS["generate_speech"]
    args = speech.arguments(text="A generated fixture voice", engine="fish_s2_pro", voice_source="model")
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        if can_submit:
            accepted, _ = speech.handler(session, control, identity, args, None)
            [run_id] = accepted["run_ids"]
            run = session.get(Run, run_id)
            assert run.status == "queued" and run.executor_type == "fish_speech"
            assert run.parameters["voice_source"] == "model" and run.parameters["parent_artifact_ids"] == []
        else:
            with pytest.raises(HTTPException) as rejected:
                speech.handler(session, control, identity, args, None)
            assert rejected.value.status_code == 409
    with control_session_factory()() as session:
        assert session.scalar(select(func.count()).select_from(Run)) == int(can_submit)


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        pytest.param({}, "available", id="observed-recipe"),
        pytest.param({"recipe": None}, "unavailable", id="missing-recipe"),
        pytest.param({"fps": 24}, "unavailable", id="wrong-frame-rate"),
        pytest.param({"configuration_source": "managed"}, "unavailable", id="missing-managed-identity"),
        pytest.param({"readiness": "checking"}, "unknown", id="checking"),
    ],
)
def test_get_capabilities_can_check_the_default_whole_recording_avatar_runtime(monkeypatch, changes, status):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from app.whole_avatars import PROFILE, RAM_MIB

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    allowed = issue(client, profile="custom", capabilities=["audio", "video", "artifacts"])
    denied = issue(client, profile="custom", capabilities=["video", "artifacts"])
    probes = []

    def probe(runner, method, path):
        probes.append((runner.timeout, method, path))
        return {
            "available": True,
            "backend": "sonic",
            "recipe": {"id": PROFILE, "observation": "a" * 64},
            "ram_mib": RAM_MIB,
            "max_side": 768,
            "max_pixels": 512 * 768,
            "fps": 25,
            "private_path": "/synthetic/avatar-engine",
            **changes,
        }

    monkeypatch.setattr(RunnerClient, "request", probe)
    capability = TOOLS["get_capabilities"]
    query = capability.arguments(check_runtime="whole_avatar")
    with integration_session(app, denied["token"]) as (session, control, principal):
        with pytest.raises(HTTPException) as exc:
            capability.handler(session, control, principal, query, None)
        assert exc.value.status_code == 403 and not probes

    with integration_session(app, allowed["token"]) as (session, control, principal):
        result, _ = capability.handler(session, control, principal, query, None)
        details = result["readiness"]
        assert {"avatar", "whole_avatar"} <= set(details["runtime_checks"])
        assert details["runtime_observation"] == {"runtime": "whole_avatar", "status": status}
        assert "avatar-engine" not in str(result)
        assert "a" * 64 not in str(result)
        assert probes == [(2.0, "GET", "/v1/avatar/whole-capabilities")]


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param(
            {"formats": ["mov", "wav", "mov", "other"]},
            {"status": "available", "input_mime_types": ["audio/wav", "audio/mp4"]},
            id="known-formats",
        ),
        pytest.param({}, {"status": "available", "input_mime_types": ["audio/wav"]}, id="legacy-wav"),
        pytest.param({"profile_sha256": None}, {"status": "unavailable"}, id="no-profile"),
        pytest.param({"formats": []}, {"status": "unavailable"}, id="no-formats"),
        pytest.param({"readiness": "checking"}, {"status": "unknown"}, id="checking"),
    ],
)
def test_get_capabilities_reports_admissible_transcription_formats(monkeypatch, changes, expected):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    allowed = issue(client, profile="custom", capabilities=["audio", "artifacts"])
    denied = issue(client, profile="custom", capabilities=["audio"])
    probes = []

    def probe(runner, method, path):
        probes.append((runner.timeout, method, path))
        return {"available": True, "profile_sha256": "a" * 64, **changes}

    monkeypatch.setattr(RunnerClient, "request", probe)
    capability = TOOLS["get_capabilities"]
    query = capability.arguments(check_runtime="transcription")
    with integration_session(app, denied["token"]) as (session, control, principal):
        with pytest.raises(HTTPException) as exc:
            capability.handler(session, control, principal, query, None)
        assert exc.value.status_code == 403 and not probes

    with integration_session(app, allowed["token"]) as (session, control, principal):
        result, _ = capability.handler(session, control, principal, query, None)
        assert result["readiness"]["runtime_observation"] == {"runtime": "transcription", **expected}
        assert "a" * 64 not in str(result)
    assert probes == [(2.0, "GET", "/v1/transcription/capabilities")]


@pytest.mark.parametrize(
    ("changes", "svi_status", "resolutions"),
    [
        pytest.param(
            {}, "available", [{"width": 832, "height": 480}, {"width": 480, "height": 832}], id="qualified"
        ),
        pytest.param(
            {"generation_profiles": None}, "available", [{"width": 832, "height": 480}], id="legacy-landscape"
        ),
        pytest.param({"eligible_gpu_indices": []}, "unavailable", None, id="no-eligible-gpu"),
        pytest.param({"managed_runtime": {}}, "unavailable", None, id="incomplete-runtime"),
        pytest.param({"native_window_frames": 80}, "unavailable", None, id="incompatible-window"),
    ],
)
def test_registered_krea_and_svi_models_point_to_their_own_scoped_runtime_checks(
    session, prepared, monkeypatch, changes, svi_status, resolutions
):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from app.svi_executor import GEOMETRY, RAM_MIB
    from sqlalchemy import func, select

    krea, _ = registered(session)
    svi, installed = install_svi(session, prepared)
    runtimes = {krea.id: "krea2", svi.id: "svi"}
    session.commit()
    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    token = issue(client, profile="custom", capabilities=["images", "video", "artifacts"])["token"]
    video_only = issue(client, profile="custom", capabilities=["video"])["token"]
    probes = []

    def probe(runner, method, endpoint):
        probes.append((runner.timeout, method, endpoint))
        if endpoint == "/v1/video/svi/capabilities":
            return {
                **GEOMETRY,
                "available": True,
                "backend": "wan22-svi-pro-q4",
                "native_window_frames": 81,
                "continuation_frames": 4,
                "memory_estimate_mib": RAM_MIB,
                "eligible_gpu_indices": [7],
                "managed_runtime": installed["managed_runtime"],
                "generation_profiles": [
                    {"id": "landscape", "width": 832, "height": 480},
                    {"id": "portrait", "width": 480, "height": 832},
                ],
                "private_path": "/synthetic/private-engine-record",
                **changes,
            }
        return {
            "available": endpoint != "/v1/video/capabilities",
            "private_path": "/synthetic/private-engine-record",
        }

    monkeypatch.setattr(RunnerClient, "request", probe)

    def call(name, identity, **args):
        tool = TOOLS[name]
        with integration_session(app, identity) as (owned, control, scope):
            result, _ = tool.handler(owned, control, scope, tool.arguments(**args), None)
            return result

    overview = call("get_capabilities", token)
    assert {"image", "video", "krea2", "svi"} <= set(overview["readiness"]["runtime_checks"])
    assert overview["readiness"]["runtime_observation"] is None
    models = call("list_models", token)["models"]
    assert {row["id"]: row["runtime_check"] for row in models if row["id"] in runtimes} == runtimes
    for model_id, runtime in runtimes.items():
        [model] = call("get_model_info", token, model_id=model_id)["models"]
        assert model["runtime_check"] == runtime and model["availability"] == "registered"
        if runtime == "svi":
            assert model["operation_recipe"] == {
                "label": "SVI Pro",
                "width": 832,
                "height": 480,
                "frames": 81,
                "fps": 15,
                "steps": 20,
                "cfg": 5,
                "image_required": True,
                "memory_mib": 18432,
                "candidate_resolutions": [
                    {"width": 832, "height": 480},
                    {"width": 480, "height": 832},
                ],
            }
    [read_only] = call("get_model_info", video_only, model_id=svi.id)["models"]
    assert "runtime_check" not in read_only
    assert read_only["operation_recipe"]["image_required"] is True
    assert call("get_capabilities", video_only)["readiness"]["runtime_checks"] == ["video"]
    with pytest.raises(HTTPException) as denied:
        call("get_capabilities", video_only, check_runtime="svi")
    assert denied.value.status_code == 403 and not probes

    for runtime, status in (("video", "unavailable"), ("svi", svi_status), ("krea2", "available")):
        observed = call("get_capabilities", token, check_runtime=runtime)
        expected = {"runtime": runtime, "status": status}
        if runtime == "svi" and resolutions is not None:
            expected["resolutions"] = resolutions
        assert observed["readiness"]["runtime_observation"] == expected
        assert "private-engine-record" not in str(observed)
        assert installed["managed_runtime"]["environment_id"] not in str(observed)
    assert probes == [
        (2.0, "GET", "/v1/video/capabilities"),
        (2.0, "GET", "/v1/video/svi/capabilities"),
        (2.0, "GET", "/v1/krea2/capabilities"),
    ]
    assert session.scalar(select(func.count()).select_from(Run)) == 0


@pytest.mark.parametrize("film", [False, True], ids=["clip", "film"])
def test_portrait_video_uses_only_the_requested_native_format(session, prepared, monkeypatch, film):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient, RunnerUnavailable
    from app.svi_executor import GEOMETRY, NAME, RAM_MIB
    from sqlalchemy import func, select
    from test_images import png

    model, installed = install_svi(session, prepared)
    session.commit()
    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    token = issue(client, profile="custom", capabilities=["video", "artifacts"])["token"]
    read_only = issue(client, profile="custom", capabilities=["video"])["token"]
    image = (
        client.post("/api/images/uploads", files={"file": ("original.png", png(), "image/png")})
        .raise_for_status()
        .json()
    )
    probes = []
    reachable = True

    def observe(runner, method, endpoint, body):
        assert (method, endpoint) == ("POST", "/v1/video/svi/model-capabilities")
        requested = body.get("generation_profile", "landscape")
        assert body == {
            "managed_runtime": installed["managed_runtime"],
            "permissions": ["filesystem_read"],
            **({"generation_profile": "portrait"} if requested == "portrait" else {}),
        }
        probes.append((runner.timeout, requested))
        if not reachable:
            raise RunnerUnavailable("/synthetic/private-runner-socket")
        if requested != "portrait":
            return {"available": False, "reason": "Unavailable /synthetic/private-landscape-engine"}
        return {
            **GEOMETRY,
            "width": 480,
            "height": 832,
            "available": True,
            "backend": "wan22-svi-pro-q4",
            "generation_profiles": [{"id": "portrait", "width": 480, "height": 832}],
            "native_window_frames": 81,
            "continuation_frames": 4,
            "memory_estimate_mib": RAM_MIB,
            "eligible_gpu_indices": [7],
            "managed_runtime": installed["managed_runtime"],
        }

    monkeypatch.setattr(RunnerClient, "request", observe)
    details = TOOLS["get_model_info"]

    def inspect(credential, **args):
        with integration_session(app, credential) as (owned, control, identity):
            result, _ = details.handler(
                owned, control, identity, details.arguments(model_id=model.id, **args), None
            )
            [entry] = result["models"]
            return entry

    assert "runtime_observation" not in inspect(token)
    with pytest.raises(HTTPException) as denied:
        inspect(read_only, check_svi_format="portrait")
    assert denied.value.status_code == 403 and not probes
    checked = inspect(token, check_svi_format="portrait")
    assert checked["availability"] == "registered" and checked["runtime_observation"] == {
        "status": "available",
        "format": "portrait",
        "width": 480,
        "height": 832,
    }
    assert installed["managed_runtime"]["environment_id"] not in str(checked)
    closed = inspect(token, check_svi_format="landscape")
    assert closed["runtime_observation"] == {
        "status": "unavailable",
        "format": "landscape",
        "width": 832,
        "height": 480,
    }
    assert "private-landscape-engine" not in str(closed)
    reachable = False
    offline = inspect(token, check_svi_format="portrait")
    assert offline["runtime_observation"] == {**checked["runtime_observation"], "status": "unknown"}
    assert "private-runner-socket" not in str(offline)
    reachable = True
    with integration_session(app, token) as (owned, _, _):
        assert owned.scalar(select(func.count()).select_from(Run)) == 0

    tool = TOOLS["animate_image"]
    args = tool.arguments(
        prompt="A slow portrait",
        model_id=model.id,
        image_artifact_id=image["id"],
        width=480,
        height=832,
        **({"duration_seconds": 10} if film else {"frames": 81}),
    )
    with integration_session(app, token, write=True) as (owned, control, identity):
        result, _ = tool.handler(owned, control, identity, args, None)
        assert result["status"] == "queued" and not result["terminal"]
        runs = [owned.get(Run, run_id) for run_id in result["run_ids"]]
        clips = [run for run in runs if run.executor_type == NAME]
        assert len(clips) == (2 if film else 1)
        for clip in clips:
            parameters = clip.parameters
            assert (parameters["width"], parameters["height"]) == (480, 832)
            assert parameters["video_model"]["definition_id"] == model.id
            assert parameters["image_artifact_id"] == image["id"]
    assert probes == [(2.0, "portrait"), (2.0, "landscape"), (2.0, "portrait"), (20, "portrait")]


def test_image_catalog_reports_supported_modes_and_unavailable_bindings():
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["images"])
    with control_session_factory()() as session:
        definition, _ = registered(session)
        definition_id = definition.id
        session.commit()
    tool = TOOLS["get_model_info"]
    args = tool.arguments(model_id=definition_id)
    with integration_session(app, grant["token"]) as (session, control, identity):
        detail, _ = tool.handler(session, control, identity, args, None)
        [model] = detail["models"]
        assert model["availability"] == "registered"
        assert model["modes"] == ["t2i", "img2img", "recompose"]
        assert model["maximum_references"] == 2
        assert "/configured/models" not in str(model)
    with control_session_factory()() as session:
        from app.models import ModelDefinition

        definition = session.get(ModelDefinition, definition_id)
        definition.metadata_json = {
            **definition.metadata_json,
            "image": {**definition.metadata_json["image"], "profile_sha256": ""},
        }
        session.commit()
    with integration_session(app, grant["token"]) as (session, control, identity):
        detail, _ = tool.handler(session, control, identity, args, None)
        assert detail["models"][0]["availability"] == "unavailable"
        assert "render_limits" not in detail["models"][0]


@pytest.mark.parametrize(
    "category,workload,checkpoint_profile,runtime_profile,cpu_offload,endpoint",
    [
        (
            "video",
            "video",
            "wan22-5b-diffusion-v1",
            "wan22-5b-linux-x86-64-python312-v1",
            True,
            "/api/video/models",
        ),
        (
            "audio",
            "speech",
            "chatterbox-v3-t3-v1",
            "chatterbox-v3-linux-x86-64-python312-v1",
            False,
            "/api/audio/models",
        ),
        (
            "audio",
            "music",
            "ace-step15-turbo-diffusion-v1",
            "ace-step15-turbo-linux-x86-64-python312-v1",
            True,
            "/api/audio/music/models",
        ),
    ],
    ids=["wan", "speech", "music"],
)
def test_model_discovery_validates_registered_media_bindings(
    monkeypatch, category, workload, checkpoint_profile, runtime_profile, cpu_offload, endpoint
):
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.models import ModelDefinition, ModelFile
    from app.runner_client import RunnerClient

    def unexpected_probe(*args, **kwargs):
        pytest.fail("Catalog reads must not probe or start a Runner")

    monkeypatch.setattr(RunnerClient, "request", unexpected_probe)
    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=[category])
    digest = "a" * 64
    runtime = {"profile": runtime_profile, "manifest_sha256": "c" * 64, "environment_id": "d" * 64}
    binding = {
        "checkpoint_profile": checkpoint_profile,
        "schema_sha256": "b" * 64,
        "managed_runtime": runtime,
        "cpu_offload": cpu_offload,
        "workload_accepted": True,
    }
    with control_session_factory()() as session:
        file = ModelFile(
            filename="fixture.safetensors",
            relative_path=f"models/store/{digest}",
            sha256=digest,
            category=category,
            availability="present",
            size_bytes=1024,
        )
        session.add(file)
        session.flush()
        model = ModelDefinition(
            name=f"Fixture {workload}",
            category=category,
            status="registered",
            file_id=file.id,
            metadata_json={workload: {"binding": binding, "sha256": digest}},
        )
        session.add(model)
        session.flush()
        identity = model.id
        session.commit()

    discover = TOOLS["list_models"]
    inspect = TOOLS["get_model_info"]
    with integration_session(app, grant["token"]) as (session, control, principal):
        catalog, _ = discover.handler(
            session, control, principal, discover.arguments(category=category), None
        )
        [listed] = catalog["models"]
        assert listed["id"] == identity and listed["availability"] == "registered"

    for changed_binding, sha256 in (
        ({key: value for key, value in binding.items() if key != "managed_runtime"}, digest),
        ({**binding, "managed_runtime": {**runtime, "profile": "different-profile"}}, digest),
        ({**binding, "managed_runtime": {**runtime, "environment_id": "unknown"}}, digest),
        ({**binding, "schema_sha256": ""}, digest),
        ({**binding, "checkpoint_profile": []}, digest),
        ([binding], digest),
        (binding, "e" * 64),
    ):
        with control_session_factory()() as session:
            model = session.get(ModelDefinition, identity)
            model.metadata_json = {workload: {"binding": changed_binding, "sha256": sha256}}
            session.commit()

        with integration_session(app, grant["token"]) as (session, control, principal):
            detail, _ = inspect.handler(
                session, control, principal, inspect.arguments(model_id=identity), None
            )
            [model] = detail["models"]
            assert model["availability"] == "unavailable"
            assert model["workload"] == workload
            assert "models/store/" not in str(model) and digest not in str(model)
        assert client.get(f"{endpoint}/{identity}/capabilities").status_code == 409


def test_model_discovery_hides_avatar_bindings_without_avatar_grants():
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.models import ModelDefinition

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    video = issue(client, profile="custom", capabilities=["video"])
    avatar = issue(client, profile="custom", capabilities=["video", "audio", "artifacts"])
    with control_session_factory()() as session:
        model = ModelDefinition(
            name="Fixture avatar needing setup",
            category="video",
            status="registered",
            metadata_json={"avatar": {"binding": {}}},
        )
        session.add(model)
        session.flush()
        identity = model.id
        session.commit()

    discover = TOOLS["list_models"]
    inspect = TOOLS["get_model_info"]
    with integration_session(app, video["token"]) as (session, control, principal):
        catalog, _ = discover.handler(session, control, principal, discover.arguments(category="video"), None)
        assert catalog["models"] == []
        with pytest.raises(HTTPException) as denied:
            inspect.handler(session, control, principal, inspect.arguments(model_id=identity), None)
        assert denied.value.status_code == 404
    with integration_session(app, avatar["token"]) as (session, control, principal):
        detail, _ = inspect.handler(session, control, principal, inspect.arguments(model_id=identity), None)
        [model] = detail["models"]
        assert model["workload"] == "avatar" and model["availability"] == "unavailable"


def test_image_specialist_enforces_profile_and_freezes_explicit_model_and_settings():
    from app.mcp_operations import _request_fingerprint, integration_session
    from app.mcp_tools import TOOLS
    from app.models import McpOperation

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    default = issue(client)
    limited = issue(client, profile="custom", capabilities=["text"])
    specialist = issue(client, profile="custom", capabilities=["images"])
    with control_session_factory()() as session:
        model, _ = registered(session)
        model_id = model.id
        session.commit()
    tool = TOOLS["generate_image"]
    for grant in (default, limited):
        with integration_session(app, grant["token"]) as (_, _, identity):
            assert not tool.exposed(identity)
    with integration_session(app, specialist["token"], write=True) as (session, control, identity):
        assert tool.exposed(identity)
        payload = tool.arguments.model_validate(
            {
                "prompt": "Fixture Warsaw",
                "model": model_id,
                "width": 768,
                "height": 1024,
                "steps": 8,
                "idempotency_key": "image-fixture",
            }
        )
        result, _ = tool.handler(session, control, identity, payload, "http://127.0.0.1:8765")
        replay, _ = tool.handler(session, control, identity, payload, "http://127.0.0.1:8765")
        assert result["operation_id"] == replay["operation_id"]
        assert result["status"] == "queued"
        run = session.get(Run, result["run_ids"][0])
        assert run.executor_type == "photo_pipe"
        assert run.parameters["image_model"]["definition_id"] == model_id
        assert [run.parameters[key] for key in ("width", "height", "steps")] == [768, 1024, 8]

        receipt = control.get(McpOperation, result["operation_id"])
        canonical_hash = receipt.request_hash
        previous_input = payload.model_copy(update={"model": f"{{{model_id.upper()}}}"})
        previous_fields = previous_input.model_dump(mode="json", exclude={"wait_seconds", "idempotency_key"})
        receipt.request_hash = _request_fingerprint("generate_image", previous_fields)
        control.flush()
        assert receipt.request_hash != canonical_hash

        migrated, _ = tool.handler(session, control, identity, previous_input, "http://127.0.0.1:8765")
        assert migrated == result and receipt.request_hash == canonical_hash
        replay, _ = tool.handler(session, control, identity, payload, "http://127.0.0.1:8765")
        assert replay == result
    unknown = tool.arguments.model_validate({"prompt": "Fixture", "model": "unknown-model"})
    with pytest.raises(HTTPException) as unavailable:
        with integration_session(app, specialist["token"], write=True) as (session, control, identity):
            tool.handler(session, control, identity, unknown, "http://127.0.0.1:8765")
    assert unavailable.value.status_code == 422


def test_upscale_receipt_identifies_realesrgan_from_the_saved_photo_run():
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from test_images import upload

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    token = issue(client, profile="custom", capabilities=["images", "artifacts"])["token"]
    source = upload(client)["id"]
    tool = TOOLS["upscale_image"]
    with integration_session(app, token, write=True) as (session, control, identity):
        result, _ = tool.handler(session, control, identity, tool.arguments(artifact_id=source), None)
        [run_id] = result["run_ids"]
        run = session.get(Run, run_id)
        assert (run.parameters["backend"], run.parameters["mode"]) == ("qwen", "upscale")
        assert result["model"] == "RealESRGAN"
        assert result["media_models"] == [
            {
                "run_id": run_id,
                "capability": "image.upscale",
                "model_id": "realesrgan",
                "model": "RealESRGAN",
                "settings": {},
            }
        ]


def test_upload_reuses_canonical_image_validation_and_delivers_original_once():
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client)
    tool = TOOLS["upload_artifact"]
    image = io.BytesIO()
    Image.new("RGB", (4, 3), "red").save(image, "PNG")
    upload = tool.arguments.model_validate(
        {
            "filename": "reference.png",
            "kind": "image",
            "idempotency_key": "same-binary",
            "data_base64": base64.b64encode(image.getvalue()).decode(),
        }
    )
    for attempt in range(2):
        with integration_session(app, grant["token"], write=True) as (session, control, identity):
            result, _ = tool.handler(session, control, identity, upload, "http://127.0.0.1:8765")
        if attempt == 0:
            created = result["id"]
        assert result["id"] == created
    assert result["dimensions"] == {"width": 4, "height": 3}
    headers = {"Authorization": f"Bearer {grant['token']}"}
    download = client.get(result["download_url"], headers={**headers, "Range": "bytes=0-7"})
    assert download.status_code == 206
    assert download.content == image.getvalue()[:8]
    assert client.get(result["download_url"]).status_code == 401

    invalid = upload.model_copy(update={"idempotency_key": "bad-image", "data_base64": "b3RoZXI="})
    with pytest.raises(HTTPException) as rejected:
        with integration_session(app, grant["token"], write=True) as (session, control, identity):
            tool.handler(session, control, identity, invalid, "http://127.0.0.1:8765")
    assert rejected.value.status_code == 422


@pytest.mark.parametrize("grant_artifacts", [False, True], ids=["research-only", "library-access"])
def test_research_replays_once_and_returns_only_granted_library_fields(monkeypatch, grant_artifacts):
    import json

    from app.config import clear_settings_cache
    from app.engine import tick
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS

    monkeypatch.setenv("AI_STATION_WEB_SEARCH_URL", "http://127.0.0.1:18778")
    clear_settings_cache()
    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    capabilities = ["research", "artifacts"] if grant_artifacts else ["research"]
    grant = issue(client, profile="custom", capabilities=capabilities)
    sources = [
        {"id": 1, "url": "https://docs.python.org/3/", "title": "Python", "snippet": "A public reference"}
    ]
    searched = []

    async def search(query):
        searched.append(query)
        return {"query": query, "provider": "fixture", "partial": False, "sources": sources}

    monkeypatch.setattr("app.web_search.search", search)
    origin = "http://127.0.0.1:8765"
    research = TOOLS["web_research"]
    args = research.arguments(query="Python documentation", idempotency_key="search-fixture")
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        accepted, _ = research.handler(session, control, identity, args, origin)
        assert accepted["status"] == "queued" and accepted["web_research"] is None
    [run_id] = accepted["run_ids"]
    with control_session_factory()() as session:
        assert tick(session, "research-fixture") == run_id
        assert session.get(Run, run_id).executor_type == "assistant_web"
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        result, _ = research.handler(session, control, identity, args, origin)
    assert result["operation_id"] == accepted["operation_id"] and result["status"] == "succeeded"
    assert searched == [args.query] and result["web_research"]["sources"] == sources
    if not grant_artifacts:
        assert result["artifacts"] == [] and "artifact_id" not in result["web_research"]
        return
    [artifact] = result["artifacts"]
    assert artifact["id"] == result["web_research"]["artifact_id"]
    assert artifact["type"] == "json" and artifact["run_id"] == run_id
    headers = {"Authorization": f"Bearer {grant['token']}"}
    downloaded = client.get(artifact["download_url"], headers=headers).raise_for_status()
    assert json.loads(downloaded.content)["sources"] == sources
    library = TOOLS["list_artifacts"]
    with integration_session(app, grant["token"]) as (session, control, identity):
        listed, _ = library.handler(session, control, identity, library.arguments(kind="json"), origin)
    assert listed["artifacts"] == [artifact]


def test_create_document_delivers_original_markdown_and_deduplicates_retries():
    import hashlib

    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["documents", "artifacts"])
    create = TOOLS["create_document"]
    body = "# Łódź notes\n\n    Indented text\n\n"
    args = create.arguments(filename="field-notes.md", content=body, idempotency_key="notes")
    origin = "http://127.0.0.1:8765"
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        created, _ = create.handler(session, control, identity, args, origin)
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        replay, _ = create.handler(session, control, identity, args, origin)
        assert replay == created
        with pytest.raises(HTTPException) as denied:
            changed = args.model_copy(update={"content": body + "Another line"})
            create.handler(session, control, identity, changed, origin)
        assert denied.value.status_code == 409
    headers = {"Authorization": f"Bearer {grant['token']}"}
    content = browser().get(created["download_url"], headers=headers).raise_for_status().content
    assert content == body.encode()
    assert (
        created["mime_type"] == "text/markdown" and created["sha256"] == hashlib.sha256(content).hexdigest()
    )


@pytest.mark.parametrize("large_report", [False, True], ids=["short", "large"])
def test_transcribe_audio_returns_text_and_portable_timestamped_files(monkeypatch, large_report):
    import json

    from app import mcp_protocol
    from app.engine import tick
    from app.mcp_operations import integration_session
    from app.mcp_results import transcription_outputs
    from app.mcp_tools import TOOLS
    from app.models import Artifact
    from app.runner_client import RunnerClient
    from test_transcription import fake, wav

    fake(monkeypatch)
    segments = [{"start": 0, "end": 1, "text": "Hello"}]
    if large_report:
        segments = [
            {"start": quarter / 4, "end": (quarter + 1) / 4, "text": "spoken words " * 700}
            for quarter in range(4)
        ]
        request = RunnerClient.request

        def long_report(self, method, path, payload=None):
            result = request(self, method, path, payload)
            if path.endswith("/report"):
                return {**result, "segments": segments, "text": transcript}
            return result

        monkeypatch.setattr(RunnerClient, "request", long_report)
    transcript = "\n".join(segment["text"] for segment in segments)
    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["audio", "artifacts"])
    origin = "http://127.0.0.1:8765"
    upload = TOOLS["upload_artifact"]
    transcribe = TOOLS["transcribe_audio"]
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        source, _ = upload.handler(
            session,
            control,
            identity,
            upload.arguments(
                kind="audio", filename="voice.wav", data_base64=base64.b64encode(wav()).decode()
            ),
            origin,
        )
        args = transcribe.arguments(audio_artifact_id=source["id"], language="pl", idempotency_key="voice")
        queued, _ = transcribe.handler(session, control, identity, args, origin)
    assert queued["status"] == "queued"
    [run_id] = queued["run_ids"]
    with control_session_factory()() as session:
        assert tick(session, "mcp-transcription-fixture") == run_id
        assert session.get(Run, run_id).executor_type == "whisper_transcribe"
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        result, _ = transcribe.handler(session, control, identity, args, origin)
    assert result["status"] == "succeeded", result["error"]
    assert result["operation_id"] == queued["operation_id"] and result["run_ids"] == [run_id]
    outputs = {artifact["filename"]: artifact for artifact in result["artifacts"]}
    assert set(outputs) == {"transcript.txt", "transcript.srt", "transcript.json"}
    artifact_ids = {suffix: outputs[f"transcript.{suffix}"]["id"] for suffix in ("txt", "srt", "json")}
    assert result["transcription"] == {
        "text": transcript[:32_000],
        "language": "pl",
        "duration_seconds": 1,
        "truncated": large_report,
        "artifact_ids": artifact_ids,
    }
    assert queued["transcription"] is None
    if large_report:
        with monkeypatch.context() as limits:
            limits.setattr(mcp_protocol, "MAX_TOOL_RESULT_BYTES", 8192)
            compact = mcp_protocol.tool_result(result)
            assert mcp_protocol.fits_event(compact)
        assert compact.structured_content["details_truncated"]
        excerpt = compact.structured_content["transcription"]
        assert excerpt["artifact_ids"] == artifact_ids and excerpt["truncated"]
        assert 0 < len(excerpt["text"]) < len(result["transcription"]["text"])
    headers = {"Authorization": f"Bearer {grant['token']}"}
    mcp = browser()
    txt = mcp.get(outputs["transcript.txt"]["download_url"], headers=headers).raise_for_status().content
    srt = mcp.get(outputs["transcript.srt"]["download_url"], headers=headers).raise_for_status().content
    report = mcp.get(outputs["transcript.json"]["download_url"], headers=headers).raise_for_status().content
    assert txt == transcript.encode()
    first_end = "00:00:00,250" if large_report else "00:00:01,000"
    first_srt = f"00:00:00,000 --> {first_end}\n{segments[0]['text']}"
    assert first_srt.encode() in srt
    assert json.loads(report)["segments"] == segments

    with control_session_factory()() as session:
        # Simulate a stored TXT record whose fingerprint no longer matches the inline report.
        session.get(Artifact, artifact_ids["txt"]).sha256 = "0" * 64
        session.commit()
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        refreshed, _ = transcribe.handler(session, control, identity, args, origin)
    assert refreshed["operation_id"] == result["operation_id"] and refreshed["status"] == "succeeded"
    assert refreshed["transcription"]["text"] == "" and refreshed["transcription"]["source_unavailable"]
    assert refreshed["transcription"]["artifact_ids"] == {key: artifact_ids[key] for key in ("srt", "json")}
    with control_session_factory()() as session:
        session.get(Artifact, artifact_ids["txt"]).sha256 = outputs["transcript.txt"]["sha256"]
        session.commit()
    with integration_session(app, grant["token"]) as (session, _, identity):
        # Audio-only Chat can receive current inline text without Library file links.
        unlinked = transcription_outputs(session, None, [session.get(Run, run_id)], identity.owner_id)
        assert unlinked[run_id] == {
            key: value for key, value in result["transcription"].items() if key != "artifact_ids"
        }


def test_mcp_speech_preserves_default_voice_leveling_and_native_media(audio_bridge):
    from app.engine import tick
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS
    from app.models import Artifact

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="custom", capabilities=["audio", "artifacts"])
    source = speech_reference(client)
    speech = TOOLS["generate_speech"]
    args = speech.arguments(
        text="Witaj", reference_artifact_id=source["id"], idempotency_key="speech-fixture"
    )
    origin = "http://127.0.0.1:8765"
    with integration_session(app, grant["token"]) as (session, control, identity):
        capability = TOOLS["get_capabilities"]
        result, _ = capability.handler(
            session, control, identity, capability.arguments(check_runtime="speech"), origin
        )
        observation = result["readiness"]["runtime_observation"]
        assert observation["status"] == "available"
        assert observation["engines"]["chatterbox"] == {"status": "available", "voice_sources": ["reference"]}
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        accepted, _ = speech.handler(session, control, identity, args, origin)
        [run_id] = accepted["run_ids"]
        assert session.get(Run, run_id).parameters["level_volume"] is True
    with control_session_factory()() as session:
        assert tick(session, "mcp-speech-fixture") == run_id
    with integration_session(app, grant["token"]) as (session, control, identity):
        status = TOOLS["get_status"]
        result, _ = status.handler(
            session, control, identity, status.arguments(operation_id=accepted["operation_id"]), origin
        )
        assert result["status"] == "succeeded", result["error"]
        [artifact] = result["artifacts"]
        saved = session.get(Artifact, artifact["id"])
        assert saved.metadata_json["audio_leveling"]["profile"] == "speech-volume-v3"
        assert saved.parent_artifact_ids == [source["id"]]
        retrieve = TOOLS["get_artifact"]
        details, media = retrieve.handler(
            session, control, identity, retrieve.arguments(artifact_id=artifact["id"]), origin
        )
        assert details["duration_seconds"] == pytest.approx(0.2)
        assert details["embedded"] == "original" and media.mime_type == "audio/wav"
        assert media.data.startswith(b"RIFF")


def test_agent_draft_and_manually_launched_agent_require_review():
    from app.mcp_operations import integration_session
    from app.mcp_tools import TOOLS

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client, profile="extended")
    origin = "http://127.0.0.1:8765"
    draft = TOOLS["create_agent"]
    launch = TOOLS["run_agent"]
    args = draft.arguments.model_validate(
        {
            "instruction": "Provide a short weekly summary of supplied text.",
            "model": "fixture-model",
            "idempotency_key": "agent-draft",
        }
    )
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        draft_view, _ = draft.handler(session, control, identity, args, origin)
        row = draft_view["agent"]
        assert row["enabled"] is False
        assert row["next_run_at"] is None
    review = client.post(
        f"/api/agents/{row['id']}/enabled", json={"enabled": True, "expected_updated_at": row["updated_at"]}
    )
    review.raise_for_status()
    with integration_session(app, grant["token"], write=True) as (session, control, identity):
        args = launch.arguments.model_validate(
            {
                "agent_id": row["id"],
                "expected_updated_at": review.json()["updated_at"],
                "idempotency_key": "run-agent",
            }
        )
        result, _ = launch.handler(session, control, identity, args, origin)
        assert result["status"] == "waiting_for_approval"
        assert result["approval_run_ids"] == result["run_ids"]


def test_large_image_uses_a_preview_and_preserves_original(tmp_path):
    from app.artifacts import register_file
    from app.mcp_operations import integration_session
    from app.mcp_transfer import MAX_INLINE_BYTES, artifact_payload

    client = browser()
    client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    client.put(SETTINGS, json={"enabled": True}).raise_for_status()
    grant = issue(client)
    pixels = random.Random(17).randbytes(768 * 768 * 3)
    large = tmp_path / "large.png"
    Image.frombytes("RGB", (768, 768), pixels).save(large)
    assert large.stat().st_size > MAX_INLINE_BYTES
    with integration_session(app, grant["token"], write=True) as (session, _, _identity):
        artifact = register_file(
            session,
            source=large,
            artifact_type="image",
            mime_type="image/png",
            original_filename=large.name,
            run_id=None,
        )
        artifact_id = artifact.id
    with integration_session(app, grant["token"]) as (session, control, identity):
        result, preview = artifact_payload(session, control, identity, artifact_id, "http://127.0.0.1:8765")
    assert result["embedded"] == "preview"
    assert preview.mime_type == "image/jpeg" and len(preview.data) <= MAX_INLINE_BYTES
    response = client.get(result["download_url"], headers={"Authorization": f"Bearer {grant['token']}"})
    response.raise_for_status()
    assert response.content == large.read_bytes()


@pytest.mark.parametrize(
    "flow", ["publish", "stop-before-preview", "retry-publish", "older-preview", "older-preview-account"]
)
def test_sound_effects_specialist_tracks_preview_lifecycle(sound_bridge, flow, monkeypatch, request):  # noqa: F811
    from datetime import timedelta

    from app.engine import tick
    from app.mcp_operations import integration_session
    from app.mcp_results import StatusRequest, get_operation
    from app.mcp_tools import TOOLS
    from app.runner_client import RunnerClient
    from app.runs import mark_failed, transition
    from app.state import RunStatus

    if flow == "older-preview-account":
        admin, client, _ = request.getfixturevalue("accounts")
    else:
        admin = client = browser()
        client.put("/api/operator-auth", json={"password": PASSWORD}).raise_for_status()
    admin.put(SETTINGS, json={"enabled": True}).raise_for_status()
    older_preview = flow in {"older-preview", "older-preview-account"}
    grant = issue(client, profile="extended")
    token = grant["token"]
    credential_id = grant["credential"]["id"]
    video_id = source_video(client)
    tool = TOOLS["generate_sound_effects"]
    with integration_session(app, token, write=True) as (session, control, identity):
        assert tool.exposed(identity)
        result, _ = tool.handler(
            session,
            control,
            identity,
            tool.arguments(video_artifact_id=video_id, prompt="Forest at night"),
            "http://127.0.0.1:8765",
        )
        [run_id] = result["run_ids"]
        run = session.get(Run, run_id)
        assert run.executor_type == "mmaudio_effects"
        assert run.parameters["video_artifact_id"] == video_id
        if flow == "retry-publish":
            transition(session, run, RunStatus.CLAIMED, event_type="fixture.claimed")
            mark_failed(session, run, "FixtureEffectsFailure", "The synthetic sound attempt failed")
    if flow == "retry-publish":
        from uuid import uuid4

        original = run_id
        with monkeypatch.context() as patch:
            patch.setattr(RunnerClient, "inspect_process", lambda *_: {"alive": False})
            retry = (
                client.post(
                    f"/api/generation/media/{original}/retry", json={"client_request_id": str(uuid4())}
                )
                .raise_for_status()
                .json()
            )
        assert retry["task_id"] == result["task_id"] and retry["parent_run_id"] == original
        run_id = retry["id"]
    with control_session_factory()() as session:
        assert tick(session, "mcp sound effects fixture") == run_id
        preview_id = session.get(Run, run_id).metadata_json["effects_preview_run_id"]
    with integration_session(app, token) as (session, control, identity):
        pending = get_operation(session, control, identity, result["operation_id"])
        assert pending["terminal"] is False and pending["run_status"] == "succeeded"
        assert pending["status"] == "queued" and preview_id in pending["run_ids"]
        assert pending["next_action"]["tool"] == "get_status"
        [stem] = pending["artifacts"]
        assert stem["mime_type"] == "audio/wav"
        assert "soundtrack_mixes" not in pending
    assert client.get(SETTINGS).json()["usage"][credential_id]["active"] == 1

    if flow == "stop-before-preview":
        cancel = TOOLS["cancel"]
        with integration_session(app, token, write=True) as (session, control, identity):
            stopped, _ = cancel.handler(
                session, control, identity, cancel.arguments(operation_id=result["operation_id"]), None
            )
            assert stopped["status"] == "canceled" and stopped["terminal"] is True
            assert session.get(Run, preview_id).status == "canceled"
            assert "soundtrack_mixes" not in stopped
    else:
        with control_session_factory()() as session:
            assert tick(session, "mcp sound preview fixture") == preview_id
            if older_preview:
                render = session.get(Run, preview_id)
                later = {
                    "task_id": render.task_id,
                    "owner_id": render.owner_id,
                    "conversation_id": render.conversation_id,
                    "status": "succeeded",
                    "created_at": render.created_at + timedelta(seconds=1),
                }
                session.execute(Run.__table__.insert(), [later] * 1024)
                session.commit()
        with integration_session(app, token) as (session, control, identity):
            finished = get_operation(session, control, identity, result["operation_id"])
        assert finished["status"] == "succeeded" and finished["terminal"] is True, finished["error"]
        [preview] = [item for item in finished["artifacts"] if item["type"] == "video"]
        if older_preview:
            assert preview_id not in finished["run_ids"] and preview["run_id"] == preview_id
        assert finished["soundtrack_mixes"] == [
            {
                "video_artifact_id": preview["id"],
                "run_id": preview_id,
                "source_video_artifact_id": video_id,
                "soundtrack_artifact_id": stem["id"],
            }
        ]
        with integration_session(app, token) as (session, control, identity):
            stem_page = get_operation(
                session,
                control,
                identity,
                result["operation_id"],
                page=StatusRequest(operation_id=result["operation_id"], artifact_limit=1),
            )
        assert stem_page["artifacts"] == [stem]
        assert stem_page["soundtrack_mixes"] == finished["soundtrack_mixes"]
    assert client.get(SETTINGS).json()["usage"][credential_id]["active"] == 0
