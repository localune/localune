from types import SimpleNamespace
from uuid import uuid4

import pytest
from app import avatar_conversation as avatar
from app import chat
from app.db import control_session_factory
from app.live_executor import LiveExecutor
from app.models import Run
from app.runner_client import RunnerClient
from test_account_private_api import accounts as accounts
from test_account_private_api import private_app as private_app
from test_account_private_api import upload
from test_transcription import wav


@pytest.fixture
def prepared(accounts, monkeypatch):
    _, alice, bob = accounts
    portrait, _ = upload(alice, "green")
    audio = alice.post("/api/audio/uploads", files={"file": ("ref.wav", wav(3), "audio/wav")})
    assert audio.status_code == 201, audio.text
    model = str(uuid4())
    monkeypatch.setattr(
        avatar.llama, "catalog_models", lambda session: [dict(id=model, name="Small", size_bytes=800)]
    )
    monkeypatch.setattr(
        avatar.llama, "instances", lambda session: pytest.fail("profile listing inspected runtime history")
    )
    body = dict(
        portrait=portrait,
        voice=audio.json()["id"],
        model=model,
        authorized=True,
        persona="Be brief.",
        name="Test",
        language="pl",
        knowledge="notes",
    )
    return alice, bob, str(uuid4()), body


def test_private_profiles_and_permission(prepared):
    alice, bob, key, body = prepared
    path = "/api/live/avatars/" + key
    for changes in (
        {"authorized": False},
        {"voice": body["portrait"]},
        {"voice": str(uuid4())},
        {"path": "/tmp/path"},
        {"model": str(uuid4())},
    ):
        assert alice.put(path, json={**body, **changes}).status_code == 422
    assert bob.put(path, json=body).status_code == 422
    result = alice.put(path, json=body)
    assert result.status_code == 200, result.text
    assert result.json()["version"] == 1
    assert alice.put(path, json=body).status_code == 409
    assert alice.get("/api/live/avatars").json()["profiles"] == [result.json()]
    assert bob.get("/api/live/avatars").json()["profiles"] == []
    assert bob.delete(path + "?version=1").status_code == 409
    assert alice.put(path, json={**body, "expected_version": 1}).json()["version"] == 2
    assert alice.delete(path + "?version=1").status_code == 409
    assert alice.delete(path + "?version=2").status_code == 200


@pytest.fixture
def started(prepared, monkeypatch):
    alice, bob, key, body = prepared

    def caps(self, method, path, json=None):
        assert method == "GET" and path == "/v1/live/capabilities?mode=conversation"
        return dict(
            available=True,
            eligible_gpu_indices=[3, 7],
            managed_runtime=dict(
                profile="live-portrait-linux-x86-64-python312-v1",
                manifest_sha256="a" * 64,
                environment_id="b" * 64,
            ),
            speech_identity="c" * 64,
        )

    monkeypatch.setattr(RunnerClient, "request", caps)
    monkeypatch.setattr(
        avatar.model_selection, "resolve", lambda *a: (SimpleNamespace(id=body["model"]), None)
    )
    monkeypatch.setattr(avatar.llama, "loadable_model", lambda x: True)
    monkeypatch.setattr(
        avatar.llama,
        "instances",
        lambda s: [
            SimpleNamespace(
                id=str(uuid4()), metadata_json=dict(gpus=[3], model_file_id=body["model"]), status="ready"
            )
        ],
    )
    result = alice.put("/api/live/avatars/" + key, json=body)
    assert result.status_code == 200, result.text
    request = dict(avatar_id=key, mode="conversation", avatar_version=1, client_request_id=str(uuid4()))
    url = "/api/live/sessions"
    assert alice.post(url, json={**request, "image_artifact_id": body["portrait"]}).status_code == 422
    result = alice.post(url, json=request)
    assert result.status_code == 202, result.text
    run = result.json()["run"]
    assert alice.post(url, json=request).json()["run"]["id"] == run["id"]
    assert bob.get(url + "/" + run["id"]).status_code == 404
    assert run["parameters"]["eligible_gpu_indices"] == [7]
    return run


def test_bound_conversation_cancellation_and_dispatch(prepared, started):
    from ai_station_runner.live_contract import LiveRequest

    alice, _, _, _ = prepared
    with control_session_factory()() as db:
        item = db.get(Run, started["id"])
        assert db.get(avatar.Conversation, item.parameters["avatar_conversation_id"]).personal_memory is False
        item.allocated_resources = {"gpus": ["7"]}
        native = LiveExecutor()._start(SimpleNamespace(request=lambda *args: args[-1]), item, None, None)
        assert LiveRequest.model_validate(native).ram_mib == 16384
        assert native["gpus"] == [7] and native["speech_identity"] == "c" * 64
        assert "persona" not in str(native)
    assert alice.post("/api/runs/" + started["id"] + "/cancel").status_code == 200
    assert alice.get("/api/live/sessions/" + started["id"]).json()["run"]["status"] == "canceled"


def test_meeting_requires_a_local_admin_and_explicit_conversation(prepared, started, accounts, monkeypatch):
    from app.data_access import DataScope
    from app.live import meeting_access

    admin, alice, _ = accounts
    _, _, key, _ = prepared
    request = dict(
        client_request_id=str(uuid4()), avatar_id=key, avatar_version=1, mode="conversation", meeting=True
    )
    url = "/api/live/sessions"
    assert alice.post(url, json=request).status_code == 403
    assert alice.post(url, json={**request, "meeting": "true"}).status_code == 422
    assert (
        admin.post(
            url, json={"client_request_id": str(uuid4()), "image_artifact_id": str(uuid4()), "meeting": True}
        ).status_code
        == 422
    )
    assert admin.post(url, json=request).status_code == 409
    assert "meeting_camera" not in started["parameters"]
    scope = DataScope("admin", administrator=True)
    assert meeting_access(scope, "localhost") and not meeting_access(scope, "example.org")
    assert not meeting_access(DataScope("admin", administrator=True, inspect_all=True), "localhost")
    monkeypatch.setattr(
        RunnerClient,
        "request",
        lambda *a, **kw: dict(available=True, meeting_camera="v4l2", renderer="flashhead-lite"),
    )
    caps = "/api/live/capabilities?mode=conversation"
    assert admin.get(caps).json()["meeting_camera"] == "v4l2"
    assert "meeting_camera" not in alice.get(caps).json()


def test_tool_grants_and_revocation(prepared, started, monkeypatch):
    alice, bob, key, body = prepared
    url = "/api/live/sessions/" + started["id"] + "/ask"
    q = dict(client_request_id=str(uuid4()), text="Cześć")
    assert alice.post(url, json=q).status_code == 409
    with control_session_factory()() as db:
        run = db.get(Run, started["id"])
        run.status = "running"
        run.metadata_json = {"live_ready": True}
        db.commit()
    assert bob.post(url, json=q).status_code == 404
    for extra in [{"search_query": "anything"}, {"web_on_request": True}, {"image": True}]:
        assert alice.post(url, json={**q, **extra}).status_code == 403
    monkeypatch.setattr(
        chat, "accept_scoped_turn", lambda turn, session, **kwargs: turn.model_dump(mode="json")
    )
    result = alice.post(url, json=q)
    assert result.status_code == 202, result.text
    assert result.json()["action"] == "chat" and result.json()["execution_mode"] == "local"
    path = "/api/live/avatars/" + key
    assert alice.delete(path + "?version=1").status_code == 200
    assert alice.post(url, json=q).status_code == 409
    assert alice.put(path, json=body).status_code == 200
    assert alice.post(url, json=q).status_code == 409


@pytest.mark.parametrize("turbo,fallback", [(False, False), (True, False), (True, True)])
def test_flashhead_shares_only_the_bound_load_and_retains_reservations(started, turbo, fallback):
    from ai_station_runner.live_contract import LiveRequest
    from app.models import ResourceLock, RuntimeInstance
    from app.resources import active_locks, release_run_locks

    with control_session_factory()() as db:
        item = db.get(Run, started["id"])
        instance = item.parameters["instance_id"]
        load = Run(
            task_id=item.task_id,
            owner_id=item.owner_id,
            status="succeeded",
            executor_type="llama_load",
            parameters={"instance_id": instance, "gpus": [3, 7]},
            allocated_resources={"gpu_identity_by_index": {"3": "a", "7": "b"}},
        )
        db.add(load)
        db.flush()
        db.add(
            RuntimeInstance(
                id=instance,
                runtime_key="llama.cpp",
                ownership="managed",
                name="QA",
                status="ready",
                endpoint=item.parameters["endpoint"],
                metadata_json={"load_run_id": load.id, "gpus": [3, 7]},
            )
        )
        db.flush()
        item.parameters = {
            **item.parameters,
            "renderer": "flashhead-lite",
            **({"meeting_camera": "v4l2"} if turbo else {}),
            **({"recognizer": "whisper-turbo-cuda"} if turbo else {}),
            "eligible_gpu_indices": [3, 7],
            "avatar_load_id": load.id,
        }
        item.requested_gpu = "3"
        hardware = {
            "gpus": [
                dict(index=3, uuid="a", memory_total_mib=12288, memory_used_mib=3400),
                dict(index=7, uuid="b", memory_total_mib=12288, memory_used_mib=4700),
            ]
        }
        runner = LiveExecutor()
        with pytest.raises(ValueError, match="holds both"):
            runner.reserve_devices_from_hardware(db, item, hardware)
        db.add_all(ResourceLock(resource_key=f"gpu:{i}", run_id=load.id) for i in [3, 7])
        db.flush()
        hardware["gpus"][0]["uuid"] = "wrong"
        with pytest.raises(ValueError, match="identity"):
            runner.reserve_devices_from_hardware(db, item, hardware)
        hardware["gpus"][0]["uuid"] = "a"
        if turbo:
            hardware["gpus"][0]["memory_used_mib"] = 4700
            with pytest.raises(ValueError, match="Insufficient"):
                runner.reserve_devices_from_hardware(db, item, hardware)
            hardware["gpus"][0]["memory_used_mib"] = 3400
        item.parameters = {**item.parameters, "allow_cpu_transcription": True}
        if fallback:
            hardware["gpus"][1]["memory_used_mib"] = 5889
            with pytest.raises(ValueError, match="6400 MiB"):
                runner.reserve_devices_from_hardware(db, item, hardware)
            hardware["gpus"][1]["memory_used_mib"] = 5361
            hardware["gpus"][0]["memory_used_mib"] = 4989
            with pytest.raises(ValueError, match="7300 MiB"):
                runner.reserve_devices_from_hardware(db, item, hardware)
            hardware["gpus"][0]["memory_used_mib"] = 3859
        gpu_stt = turbo and not fallback
        assert runner.reserve_devices_from_hardware(db, item, hardware) == ("3" if gpu_stt else "7")
        assert runner.reserve_devices_from_hardware(db, item, hardware) is None
        native = runner._start(SimpleNamespace(request=lambda *args: args[-1]), item, None, None)
        parsed = LiveRequest.model_validate(native)
        assert parsed.gpus == ([3, 7] if gpu_stt else [7, 3])
        assert bool(parsed.cpu_transcription) == fallback
        from app.live import view

        assert view(item)["cpu_transcription"] == fallback
        assert parsed.recognizer == ("whisper-turbo-cuda" if turbo else None)
        assert native["renderer"] == "flashhead-lite"
        assert parsed.meeting_camera == ("v4l2" if turbo else None)
        if turbo:
            with pytest.raises(ValueError, match="Meeting device access ended"):
                runner.validate_inputs(db, item)
        release_run_locks(db, load.id)
        assert active_locks(db) == {"gpu:3", "gpu:7"}
        release_run_locks(db, item.id)
        assert not active_locks(db)


def test_spoken_language_follows_latest_turn_or_fixed_profile():
    profile = avatar.Profile(
        name="Test",
        model=uuid4(),
        portrait=uuid4(),
        voice=uuid4(),
        authorized=True,
        knowledge="Reference in Polish",
        persona="Be brief.",
    )
    prompt = avatar.system_prompt(profile)
    assert profile.role == "general" and "versatile conversation partner" in prompt
    assert prompt.index(profile.knowledge) < prompt.index("language of the latest user message")
    assert "admit uncertainty" in prompt
    assert prompt.index("End of reference facts.") < prompt.index("audio engine handles voice cloning")
    assert "Never assume who owns a voice" in prompt
    assert "output ONLY that content" in prompt
    assert avatar.system_prompt(profile.model_copy(update={"language": "pl"})).endswith("code pl.")


def test_avatar_documents_and_roles(prepared):
    from app.avatar_knowledge import Document, retrieve

    alice, bob, key, body = prepared
    docs = [
        dict(name="parking.txt", text="Parking przy ulicy Słonecznej jest płatny."),
        dict(name="recepcja.md", text="Recepcja działa do 22.00. Karty odbierz w recepcji."),
    ]
    path = "/api/live/avatars/" + key
    for extra in [
        dict(documents=docs * 2),
        dict(documents=[dict(name="../file", text="X")]),
        dict(documents=[dict(name="f", text="x" * 80001)]),
        dict(meeting_web=True),
        dict(grounded=True, web=True),
    ]:
        assert alice.put(path, json={**body, **extra}).status_code == 422
    saved = alice.put(
        path,
        json={
            **body,
            "documents": docs,
            "role": "reception",
            "grounded": True,
            "response_length": "detailed",
        },
    )
    assert saved.status_code == 200
    assert bob.get("/api/live/avatars").json()["profiles"] == []
    profile = avatar.Profile.model_validate(saved.json()["profile"])
    prompt = avatar.system_prompt(profile)
    assert "receptionist" in prompt and "exclusively" in prompt and "paragraphs" in prompt
    assert "Parking" not in prompt
    assert retrieve(profile.documents, "Gdzie jest recepcja?")[0]["name"] == "recepcja.md"
    assert retrieve(profile.documents, "A cena?", "Słonecznej")[0]["name"] == "parking.txt"
    assert not retrieve(profile.documents, "Międzynarodowy lot")
    assert len(retrieve([Document(name="test", text="pies " * 12000)], "pies")) == 3


def test_live_web_plan_and_knowledge_are_isolated(prepared, started, monkeypatch):
    from app import avatar_knowledge, chat_providers
    from app.models import UserSetting
    from app.providers import ProviderError

    alice, _, _, _ = prepared
    monkeypatch.setattr(chat_providers, "model_endpoint", lambda *a: "llamacpp:" + str(uuid4()))
    monkeypatch.setattr(avatar.llama, "prepare_consumer", lambda *args: None)
    url = "/api/live/sessions/" + started["id"] + "/ask"
    q = dict(
        client_request_id=str(uuid4()),
        text="Sprawdź w internecie recepcja https://example.com",
        web_on_request=True,
    )
    with control_session_factory()() as db:
        live = db.get(Run, started["id"])
        live.status = "running"
        live.metadata_json = {"live_ready": True}
        live.parameters = {**live.parameters, "meeting_camera": "v4l2"}
        record = db.get(UserSetting, live.parameters["avatar_revision"])
        profile = {
            **record.value["profile"],
            "web": True,
            "documents": [{"name": "hours", "text": "Recepcja do 19"}],
        }
        record.value = {**record.value, "profile": profile}
        db.commit()
        assert alice.post(url, json=q).status_code == 403
        record.value = {**record.value, "profile": {**profile, "meeting_web": True}}
        db.commit()
        assert alice.post(url, json={**q, "image": True}).status_code == 403
        private = alice.post(
            url,
            json={
                **q,
                "client_request_id": str(uuid4()),
                "text": "Gdzie w pensjonacie Zorza odbiorę klucze?",
            },
        )
        assert private.status_code == 202, private.text
        private_run = db.get(Run, private.json()["run"]["id"])
        assert "network_read" not in private_run.effective_permissions
        assert not private_run.parameters["web_search"] and private_run.parameters["page_read"] is None
        private_run.status = "canceled"
        db.commit()
        res = alice.post(url, json=q)
        assert res.status_code == 202, res.text
        run = db.get(Run, res.json()["run"]["id"])
        assert run.parameters["max_tokens"] >= 1024
        assert run.parameters["page_read"] is None and "web_search_context" not in run.parameters
        assert run.parameters["web_search_plan_version"] == 2
        assert "Recepcja do 19" not in str(run.parameters)
        assert avatar_knowledge.lookup(db, run)[0]["name"] == "hours"
        record.value = {**record.value, "version": 2}
        db.commit()
        with pytest.raises(ProviderError):
            avatar_knowledge.lookup(db, run)


def test_avatar_planner_is_local_and_receives_only_current_question(monkeypatch):
    import asyncio

    from app import chat_providers, web_search

    calls = []

    async def stream(session, params):
        calls.append(params["messages"])
        yield '{"search_needed":false,"query":null}'

    monkeypatch.setattr(chat_providers, "completion_stream", stream)
    session = SimpleNamespace(commit=lambda: None)
    run = SimpleNamespace(
        parameters={
            "avatar_session_id": "call",
            "messages": [{"role": "system", "content": "Secret profile"}],
        }
    )
    result = asyncio.run(
        web_search.rewrite_query(session, run, "Cześć", history=["Private history"], allow_skip=True)
    )
    assert result is None
    assert len(calls[0]) == 2 and calls[0][-1]["content"] == "Cześć"
    assert "Private history" not in str(calls) and "Secret profile" not in str(calls)


def test_web_command_needs_explicit_opening_and_subject():
    for text in (
        "Sprawdź w necie, kiedy jest mecz",
        "Czy możesz mi sprawdzić w internecie pogodę?",
        "Proszę, wyszukaj w sieci program teatru",
        "Search the web for the latest results",
        "Can you check online when it opens?",
        "Busca en internet horarios",
        "Suche im Internet nach Museen",
        "Cherche sur internet les horaires",
        "Cerca su internet gli orari",
        "Pesquise na internet museus",
    ):
        assert avatar.web_command(text), text
    for text in (
        "Sprawdź w internecie.",
        "Gdzie odbiorę klucze?",
        "Nie szukaj w sieci daty",
        "Search the website for me",
        "Przetłumacz sprawdź w internecie.",
        "Do not search the web for this.",
        "What is the internet?",
        "W internecie czytałem o tym",
    ):
        assert not avatar.web_command(text), text


def test_mic_camera_standalone_and_saved_profile_without_chat(accounts, prepared, monkeypatch):
    from ai_station_runner.live_contract import LiveRequest

    admin, alice, _ = accounts
    _, _, key, body = prepared
    portrait, _ = upload(admin, "blue")
    voice = admin.post("/api/audio/uploads", files={"file": ("ref.wav", wav(3), "audio/wav")}).json()["id"]
    saved = admin.put(
        "/api/live/avatars/" + key, json={**body, "portrait": portrait, "voice": voice, "expected_version": 0}
    )
    assert saved.status_code == 200, saved.text

    def caps(self, method, path, json=None):
        assert path == "/v1/live/capabilities?mode=mic_avatar"
        return dict(
            available=True,
            eligible_gpu_indices=[3],
            meeting_camera="v4l2",
            renderer="liveportrait-mic",
            speech_identity="c" * 64,
            managed_runtime=dict(
                profile="live-portrait-linux-x86-64-python312-v1",
                manifest_sha256="a" * 64,
                environment_id="b" * 64,
            ),
        )

    monkeypatch.setattr(RunnerClient, "request", caps)
    monkeypatch.setattr(avatar, "bind", lambda *a, **kw: pytest.fail("loaded a chat model"))
    base = dict(client_request_id=str(uuid4()), mode="mic_avatar", meeting=True)
    photo = dict(**base, portrait_authorized=True, image_artifact_id=portrait)
    url = "/api/live/sessions"
    assert alice.post(url, json=photo).status_code == 403
    for changes in (
        {"meeting": False},
        {"voice_artifact_id": voice},
        {"portrait_authorized": False},
        {"avatar_id": key, "avatar_version": 1},
    ):
        assert admin.post(url, json={**photo, **changes}).status_code == 422
    assert admin.post(url, json={**photo, "image_artifact_id": body["portrait"]}).status_code == 422
    for request in [
        photo,
        {**base, "avatar_id": key, "avatar_version": 1, "client_request_id": str(uuid4())},
    ]:
        response = admin.post(url, json=request)
        assert response.status_code == 202, response.text
        run = response.json()["run"]
        assert admin.post(url, json=request).json()["run"]["id"] == run["id"]
        assert run["parameters"]["parent_artifact_ids"] == [portrait]
        assert (
            not {"avatar_conversation_id", "voice", "recognizer", "instance_id", "endpoint"}
            & run["parameters"].keys()
        )
        with control_session_factory()() as db:
            item = db.get(Run, run["id"])
            item.allocated_resources = {"gpus": ["3"]}
            native = LiveExecutor()._start(SimpleNamespace(request=lambda *args: args[-1]), item, None, None)
            actual = LiveRequest.model_validate(native)
            assert actual.gpus == [3] and actual.voice is None and actual.meeting_camera == "v4l2"
        assert (
            admin.post(
                url + "/" + run["id"] + "/ask", json={"text": "Hello", "client_request_id": str(uuid4())}
            ).status_code
            == 409
        )


def test_camera_co_residency_checks_load_and_gpu_identity(started):
    from app.models import ResourceLock, RuntimeInstance
    from app.resources import active_locks, release_run_locks

    with control_session_factory()() as db:
        item = db.get(Run, started["id"])
        instance = item.parameters["instance_id"]
        load = Run(
            task_id=item.task_id,
            owner_id=item.owner_id,
            status="succeeded",
            executor_type="llama_load",
            parameters={"instance_id": instance, "gpus": [3]},
            allocated_resources={"gpu_identity_by_index": {"3": "a"}},
        )
        db.add(load)
        db.flush()
        runtime = RuntimeInstance(
            id=instance,
            runtime_key="llama.cpp",
            ownership="managed",
            name="QA",
            status="ready",
            endpoint=item.parameters["endpoint"],
            metadata_json={"load_run_id": load.id, "gpus": [3]},
        )
        db.add_all([runtime, ResourceLock(resource_key="gpu:3", run_id=load.id)])
        db.flush()
        item.parameters = {
            "mode": "mic_avatar",
            "image": item.parameters["image"],
            "eligible_gpu_indices": [3],
        }
        item.requested_gpu = "auto"
        gpu = dict(index=3, uuid="wrong", memory_total_mib=12288, memory_used_mib=4200)

        def reserve():
            return LiveExecutor().reserve_devices_from_hardware(db, item, {"gpus": [gpu]})

        with pytest.raises(ValueError, match="identity"):
            reserve()
        gpu["uuid"] = "a"
        runtime.status = "stopped"
        assert reserve() is None
        runtime.status = "ready"
        assert reserve() == "3"
        assert item.allocated_resources["gpus"] == ["3"]
        assert reserve() is None
        release_run_locks(db, load.id)
        assert "gpu:3" in active_locks(db)
        release_run_locks(db, item.id)
        assert "gpu:3" not in active_locks(db)
