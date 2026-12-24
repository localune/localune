"""Owned live-session supervisor; model children inherit its group and memory scope."""

import asyncio
import contextlib
import json
import os
import sys
import time
from pathlib import Path

from ai_station_runner import live_environment
from ai_station_runner.environment_files import read_json
from ai_station_runner.live_broker import LiveBroker
from ai_station_runner.live_contract import LiveRequest, reference_snapshot
from ai_station_runner.live_ipc import read_async
from ai_station_runner.memory_scope import require_scope
from ai_station_runner.runtime_install import atomic_json
from ai_station_runner.speech_environment import offline_environment


async def run(body, root, folder, secret):
    from ai_station_runner import live_portrait_environment

    chat = body.mode == "conversation"
    mic = body.mode == "mic_avatar"
    turbo = body.recognizer and not body.cpu_transcription
    policy = live_portrait_environment if body.mode != "face_swap" else live_environment

    def verify_base():
        selected = policy.resolve_public(root, body.managed_runtime.model_dump())
        live_environment.model_paths(
            root, selected["environment"] / "models", live_environment.recipe(), verify_weights=True
        )
        if body.mode != "face_swap":
            policy.model_paths(
                root, selected["portrait_environment"] / "models", policy.recipe(), verify_weights=True
            )
        return selected

    if chat or mic:
        from ai_station_runner import avatar_runtime

        selected, (speech, identity) = await asyncio.gather(
            asyncio.to_thread(verify_base),
            asyncio.to_thread(
                avatar_runtime.microphone if mic else avatar_runtime.resolve,
                json.loads(os.environ["AI_STATION_LIVE_SPEECH"]),
                verify=True,
            ),
        )
        if (
            (body.renderer == "flashhead-lite") != bool(speech.get("flashhead"))
            or bool(body.recognizer) != bool(speech.get("turbo"))
            or not avatar_runtime.QUALIFIED
            or identity != body.speech_identity
        ):
            raise ValueError("Live speech runtime identity changed")
    else:
        selected = verify_base()
    environment = selected["environment"]
    children, descriptors = [], []
    listening = []

    async def child(kind, reference, gpu):
        request = {"parent_pid": os.getpid()}
        inherited = ()
        if reference is not None:
            fd = reference_snapshot(root, reference)
            descriptors.append(fd)
            inherited = (fd,)
            request.update(reference_fd=fd, reference_sha256=reference.sha256)
        flash = kind == "face" and body.renderer == "flashhead-lite"
        if kind == "face" and body.mode != "face_swap":
            request.update(
                face_detector=str(selected["face_detector"]),
                portrait_sdk=str(selected["portrait_sdk"]),
                portrait_models={
                    k: str(v)
                    for k, v in selected.items()
                    if k.startswith("portrait_") and k not in {"portrait_sdk", "portrait_environment"}
                },
            )
        if flash:
            install = speech["flashhead"]
            request.update(weights=str(install / "models"))
            argv = [str(install / "env/bin/python"), "-B", "-m", "ai_station_runner.flashhead_job"]
        elif kind == "face" and body.mode != "face_swap":
            if chat or mic:
                request.update(expressions=str(speech["expressions"]))
            argv = [
                str(selected["python"]),
                "-B",
                "-m",
                "ai_station_runner.microphone_job"
                if mic
                else "ai_station_runner.avatar_portrait"
                if chat
                else "ai_station_runner.live_portrait_job",
            ]
        elif chat:
            listener = kind == "recognizer"
            if listener and turbo:
                request.update(weights=str(speech["turbo"]), recognizer=body.recognizer)
            else:
                request.update(weights=str(speech["small" if listener else "vox"]))
            python = speech["recognizer_python" if listener else "voice_python"]
            argv = [
                str(python),
                "-B",
                "-m",
                "ai_station_runner.avatar_listener" if listener else "ai_station_runner.avatar_voice",
            ]
        elif kind == "face":
            request.update(
                {key: str(selected[key]) for key in ("face_detector", "face_recognizer", "face_swapper")}
            )
            argv = [str(selected["python"]), "-B", "-m", "ai_station_runner.live_face_job"]
        else:
            request.update(runtime_root=str(environment), seed=body.seed)
            argv = [str(selected["python"]), "-B", str(environment / "integration/bridge.py")]
        request_path = folder / ((f"face-{gpu}" if mic else kind) + "-request.json")
        atomic_json(folder, request_path.name, request)
        env = {
            **offline_environment(environment),
            "CUDA_VISIBLE_DEVICES": str(gpu),
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "MODELSCOPE_OFFLINE": "1",
            "TOKENIZERS_PARALLELISM": "false",
            "PYTHONDONTWRITEBYTECODE": "1",
            "NUMBA_CACHE_DIR": str(environment / "cache/numba"),
            "OMP_NUM_THREADS": "6" if kind == "recognizer" else "2",
            "OPENCV_IO_MAX_IMAGE_PIXELS": str(20_000_000),
            **({"PYTHONPATH": str(Path(__file__).resolve().parent.parent)} if kind == "face" or chat else {}),
            **(
                {
                    "TORCH_FORCE_WEIGHTS_ONLY_LOAD": "1",
                    "HF_HUB_OFFLINE": "1",
                    "TRANSFORMERS_OFFLINE": "1",
                    "NUMBA_CACHE_DIR": str(folder / "jit-cache"),
                    "OPENBLAS_NUM_THREADS": "1" if kind == "recognizer" else "2",
                    "OMP_WAIT_POLICY": "PASSIVE",
                }
                if chat or mic
                else {}
            ),
        }
        if kind == "recognizer" and turbo:
            env["LD_LIBRARY_PATH"] = str(speech["cublas"])
        if body.renderer:
            env.update(PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
        if flash:
            env.update(
                TORCHDYNAMO_DISABLE="1",
                TRITON_CACHE_DIR=str(folder / "triton"),
                MPLCONFIGDIR=str(folder / "mpl"),
            )
        process = await asyncio.create_subprocess_exec(
            *argv,
            str(request_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=None,
            cwd=install / "sdk" if flash else environment,
            env=env,
            pass_fds=inherited,
        )
        children.append(process)
        async with asyncio.timeout(min(240 if chat else 120, max(1, body.deadline_at - time.time()))):
            if flash:
                from ai_station_runner.avatar_listening import FRAMES

                for _ in range(FRAMES):
                    frame = await read_async(process.stdout)
                    if not frame.startswith(b"I\xff\xd8\xff") or not frame.endswith(b"\xff\xd9"):
                        raise ValueError("Invalid listening frame")
                    listening.append(b"F" + frame[1:])
            ready = await read_async(process.stdout)
        if ready[:1] != b"J" or json.loads(ready[1:]).get("ready") is not True:
            raise ValueError("Live inference worker did not become ready")
        return process

    try:
        gpu = iter(body.gpus)
        if mic:
            renderers = await asyncio.gather(*(child("face", body.image, index) for index in body.gpus))
            workers = {"camera_renderers": renderers}
        elif body.renderer:
            face, voice, recognizer = await asyncio.gather(
                child("face", body.image, body.gpus[0]),
                child("voice", body.voice, body.gpus[1]),
                child("recognizer", None, body.gpus[0] if turbo else ""),
            )
            workers = {"voice": voice, "face": face, "recognizer": recognizer, "flashhead": True}
        elif chat:
            # Load sequentially to bound the CPU peak during model conversion.
            face = await child("face", body.image, body.gpus[0])
            voice, recognizer = await asyncio.gather(
                child("voice", body.voice, body.gpus[0]), child("recognizer", None, "")
            )
            workers = {"voice": voice, "face": face, "recognizer": recognizer}
        else:
            specs = []
            if body.image:
                specs.append(("face", body.image, next(gpu)))
            if body.voice:
                specs.append(("voice", body.voice, next(gpu)))
            processes = await asyncio.gather(*(child(*spec) for spec in specs))
            workers = {spec[0]: process for spec, process in zip(specs, processes, strict=True)}
        if body.meeting_camera:
            # Only the output worker has desktop access. It inherits the live
            # job's scope, cancellation and parent lifetime, never a browser URL.
            devices = await asyncio.create_subprocess_exec(
                "/usr/bin/python3",
                "-I",
                "-B",
                str(Path(__file__).with_name("meeting_devices.py")),
                str(os.getpid()),
                body.meeting_camera,
                *(["video_only"] if mic else []),
                env={
                    "PATH": "/usr/bin:/bin",
                    "LANG": "C.UTF-8",
                    "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
                },
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
            )
            children.append(devices)
            if await asyncio.wait_for(devices.stdout.readline(), 12) != b"ready\n":
                raise RuntimeError("Could not start the meeting camera and audio devices")
            workers["meeting"] = devices.stdin
            if not mic:
                workers["meeting_status"] = devices.stdout
        broker = LiveBroker(
            **workers,
            listening=listening,
            secret=secret,
            deadline_at=body.deadline_at,
            statistics=lambda value: print(json.dumps({"live_statistics": value}), flush=True),
        )
        serving = asyncio.create_task(broker.serve(folder / "stream.sock"))
        # Socket binding must complete before publishing native readiness.
        for _ in range(100):
            if (folder / "stream.sock").exists():
                break
            if serving.done():
                await serving
            await asyncio.sleep(0.01)
        else:
            raise TimeoutError("Live stream could not bind its private socket")
        print(
            json.dumps({"live_ready": True, "face": bool(body.image), "voice": bool(body.voice)}), flush=True
        )
        exited = [asyncio.create_task(p.wait()) for p in children]
        try:
            done, _ = await asyncio.wait([serving, *exited], return_when=asyncio.FIRST_COMPLETED)
            if serving not in done:
                raise RuntimeError("A live inference process exited unexpectedly")
            await serving
        finally:
            serving.cancel()
            for task in exited:
                task.cancel()
        if broker.error:
            print(json.dumps({"live_failure": {"reason": broker.error}}), flush=True)
            raise RuntimeError("Live stream stopped after a transport or inference failure: " + broker.error)
        # Closed capture is interrupted, never transparently restarted by recovery.
        print(json.dumps({"live_disconnected": True, **broker.counts}), flush=True)
        return 75
    finally:
        for process in children:
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    process.terminate()
        for process in children:
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(process.wait(), 3)
            if process.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
        for fd in descriptors:
            os.close(fd)
        (folder / "stream.sock").unlink(missing_ok=True)


def main():
    request = Path(sys.argv[1])
    saved = read_json(request)
    root = Path(saved["data_root"]).resolve(strict=True)
    body = LiveRequest.model_validate(saved["request"])
    folder = root / "runtime/live-sessions" / str(body.run_id)
    if request != folder / "request.json" or request.resolve() != request:
        raise ValueError("Live session must use its direct owned request")
    if not 0 < body.deadline_at - time.time() <= 3600:
        raise ValueError("Live session deadline has expired or changed")
    require_scope(str(body.run_id), body.ram_mib)
    sys.exit(asyncio.run(run(body, root, folder, saved["stream_secret"])))


if __name__ == "__main__":
    main()
