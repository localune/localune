"""Co-residency for one avatar attached to its own two-device llama.cpp load."""

from sqlalchemy import select

from app.models import ResourceLock, Run, RuntimeInstance


def reserve(session, run, hardware):
    params = run.parameters
    devices = params["eligible_gpu_indices"]
    if len(devices) != 2 or len(set(devices)) != 2 or run.requested_gpu != str(devices[0]):
        raise ValueError("Invalid avatar device assignment")
    runtime = session.get(RuntimeInstance, params["instance_id"])
    if (
        runtime is None
        or runtime.status != "ready"
        or runtime.runtime_key != "llama.cpp"
        or runtime.ownership != "managed"
        or runtime.endpoint != params["endpoint"]
        or runtime.metadata_json.get("gpus") != devices
        or runtime.metadata_json.get("load_run_id") != params["avatar_load_id"]
    ):
        raise ValueError("The avatar language model has changed")
    # Keep both exclusive llama.cpp locks intact through the whole conversation.
    # A separate pair of unique keys prevents a second call. They also keep both
    # cards busy if the runtime dies before the supervisor finishes recovery.
    expected = {f"gpu:{i}" for i in devices}
    shared = {f"avatar-gpu:{i}" for i in devices}
    connection = session.connection()
    locks = dict(
        connection.execute(
            select(ResourceLock.resource_key, ResourceLock.run_id).where(
                ResourceLock.released_at.is_(None), ResourceLock.resource_key.in_(expected | shared)
            )
        ).all()
    )
    if any(locks.get(key) != params["avatar_load_id"] for key in expected):
        raise ValueError("The language model no longer holds both devices")
    if shared.intersection(locks):
        return None
    load = connection.execute(
        select(Run.parameters, Run.allocated_resources).where(
            Run.id == params["avatar_load_id"], Run.executor_type == "llama_load", Run.status == "succeeded"
        )
    ).one_or_none()
    if not load or load.parameters.get("instance_id") != runtime.id or load.parameters.get("gpus") != devices:
        raise ValueError("The avatar load identity changed")
    identity = load.allocated_resources.get("gpu_identity_by_index", {})
    gpu = {g["index"]: g for g in hardware.get("gpus", [])}
    for index in devices:
        if index not in gpu:
            return None
        card = gpu[index]
        if not card.get("uuid") or card["uuid"] != identity.get(str(index)):
            raise ValueError("The avatar device identity changed")

    # The optional recognizer shares the face card, including during
    # interruptions. Each child sees only its single negotiated device.
    def free(index):
        card = gpu[index]
        return card["memory_total_mib"] - card["memory_used_mib"]

    turbo = params.get("recognizer") == "whisper-turbo-cuda"
    # Match the larger budget to the card with more room. CPU transcription
    # changes which worker needs that card. Never move voice, face or LLM to CPU.
    smaller, larger = sorted(devices, key=free)
    fallback = (
        turbo and (free(larger) < 7900 or free(smaller) < 7300) and params.get("allow_cpu_transcription")
    )
    use_turbo = turbo and not fallback
    face, voice = (larger, smaller) if use_turbo else (smaller, larger)
    face_budget = 7900 if use_turbo else 6400
    if free(face) < face_budget or free(voice) < 7300:
        raise ValueError(
            f"Insufficient GPU memory on the station. Face needs {face_budget} MiB "
            f"(GPU {face}: {free(face):.0f} available), voice needs 7300 MiB "
            f"(GPU {voice}: {free(voice):.0f} available). Free GPU memory or "
            "stop the loaded model in Models and choose a smaller Local language model here."
        )
    session.add_all(ResourceLock(resource_key=key, run_id=run.id) for key in sorted(shared))
    run.actual_gpu = str(face)
    run.allocated_resources = {
        **run.allocated_resources,
        "gpu": str(face),
        "gpus": [str(face), str(voice)],
        "shared_load": params["avatar_load_id"],
        "cpu_transcription": bool(fallback),
    }
    session.flush()
    return run.actual_gpu


def reserve_camera(session, run, hardware, available):
    """Prefer a free GPU. Co-reside only with an owned, verified local llama.cpp load."""
    from app.resources import reserve_gpu_bundle

    cards = {int(g["index"]): g for g in hardware["gpus"]}
    candidates = sorted(
        available, key=lambda i: cards[i]["memory_total_mib"] - cards[i]["memory_used_mib"], reverse=True
    )
    if len(candidates) >= 2:
        index = reserve_gpu_bundle(session, run, candidates, 2)
        if index is not None:
            return index
    index = reserve_gpu_bundle(session, run, candidates, 1)
    if index is not None:
        return index
    locks = dict(
        session.connection()
        .execute(
            select(ResourceLock.resource_key, ResourceLock.run_id).where(ResourceLock.released_at.is_(None))
        )
        .all()
    )
    shared = []
    owner_load = None
    for i in candidates:
        key = f"avatar-gpu:{i}"
        load_id = locks.get(f"gpu:{i}")
        if key in locks or not load_id or owner_load and owner_load != load_id:
            continue
        load = session.get(Run, load_id)
        if (
            not load
            or load.owner_id != run.owner_id
            or load.executor_type != "llama_load"
            or load.status != "succeeded"
        ):
            continue
        instance = session.get(RuntimeInstance, load.parameters["instance_id"])
        if (
            not instance
            or instance.runtime_key != "llama.cpp"
            or instance.status != "ready"
            or instance.ownership != "managed"
            or instance.metadata_json.get("load_run_id") != load_id
            or i not in load.parameters["gpus"]
            or instance.metadata_json.get("gpus") != load.parameters["gpus"]
        ):
            continue
        if (
            not cards[i].get("uuid")
            or load.allocated_resources.get("gpu_identity_by_index", {}).get(str(i)) != cards[i]["uuid"]
        ):
            raise ValueError("The camera GPU identity changed")
        shared.append(i)
        owner_load = load_id
        if len(shared) == 2:
            break
    if not shared:
        return None
    session.add_all(ResourceLock(resource_key=f"avatar-gpu:{i}", run_id=run.id) for i in sorted(shared))
    run.actual_gpu = str(shared[0])
    run.allocated_resources = {
        **run.allocated_resources,
        "gpu": run.actual_gpu,
        "gpus": list(map(str, shared)),
        "shared_load": owner_load,
    }
    session.flush()
    return run.actual_gpu
