import asyncio
import json
import time

import pytest
from ai_station_runner import avatar_stream as stream
from ai_station_runner.live_broker import LiveBroker
from ai_station_runner.live_contract import LiveRequest
from ai_station_runner.live_ipc import read_async, write_async
from ai_station_runner.unix_sockets import unix_address
from pydantic import ValidationError
from test_live_session import request


def raw(kind, turn=1, data=b".", offset=0):
    return stream.HEADER.pack(b"AVTR", 1, kind, turn, offset) + data


@pytest.mark.parametrize(
    "data",
    [
        raw(1, data=b"pl" + bytes(6398)),
        raw(1, data=b"pl" + bytes(480002)),
        raw(1, data=b"pl" + bytes(6401)),
        raw(1, data=b"xx" + bytes(6400)),
        raw(2, data=b"q" * 341),
        raw(6, data=b"q" * 341),
        raw(6, data=b"a\0"),
        raw(2, data=b"\xff"),
        raw(3, data=b"/some/path"),
        raw(3, offset=1),
        raw(5, turn=0, data=b"/video"),
        raw(5, turn=0, data=bytes(4)),
        raw(5, turn=0, data=b"\0\0\0\1\2"),
        raw(5, turn=1, data=b"abcd"),
        raw(17),
        b"invalid",
    ],
)
def test_bad_stream(data):
    with pytest.raises(ValueError):
        stream.packet(data, incoming=True)


def test_closed_contract():
    from ai_station_runner.memory_scope import checked_limit

    params = request(mode="conversation", ram_mib=16384, speech_identity="c" * 64)
    params["voice"] = {**params["image"], "relative_path": "uploads/voice.wav"}
    params["managed_runtime"]["profile"] = "live-portrait-linux-x86-64-python312-v1"
    assert LiveRequest.model_validate(params).gpus == [3]
    assert checked_limit(LiveRequest.model_validate(params).ram_mib) == 16384
    for key, value in dict(
        speech_identity=None,
        permissions=["filesystem_read"],
        ram_mib=12288,
        gpus=[3, 7],
        voice=None,
        image=None,
        mode="portrait",
        voice_python="/bin/python",
    ).items():
        with pytest.raises(ValidationError):
            LiveRequest.model_validate({**params, key: value})


def test_interrupt_and_connection_lifetime(tmp_path, monkeypatch):
    async def scenario():
        started = asyncio.Event()
        stopped = asyncio.Event()
        release = asyncio.Event()
        sent = []

        async def fake(child, data, timeout=0):
            if child == "face":
                return b"F\xff\xd8\xffimage\xff\xd9"
            if child == "asr":
                return b"THello"
            sent.append(data)
            if data == b"Sfirst":
                started.set()
                await release.wait()
            if data == b"X":
                stopped.set()
            if data.startswith(b"S"):
                return b"A" + bytes(1920)
            return b"E"

        monkeypatch.setattr(stream, "call", fake)
        broker = LiveBroker(
            secret="key", deadline_at=time.time() + 9, recognizer="asr", voice="voice", face="face"
        )
        path = tmp_path / "socket"
        task = asyncio.create_task(broker.serve(path, connect_timeout=0.3))
        while not path.exists():
            await asyncio.sleep(0.002)
        with unix_address(path) as addr:
            reader, writer = await asyncio.open_unix_connection(addr)
        await write_async(writer, b"key")
        assert json.loads(await read_async(reader))["ready"]
        assert stream.packet(await read_async(reader), incoming=False)[0] == stream.IDLE
        await asyncio.sleep(0.34)
        assert not task.done()
        await write_async(writer, raw(1, 1, b"pl" + bytes(6400)))

        async def message():
            while True:
                data = await read_async(reader)
                if data.startswith(b"{") or stream.packet(data, incoming=False)[0] != stream.IDLE:
                    return data

        assert json.loads(await message()) == {"turn": 1, "transcript": "Hello"}
        await write_async(writer, raw(2, 2, b"first"))
        await started.wait()
        await write_async(writer, raw(3, 3))
        await write_async(writer, raw(2, 4, b"second"))
        await asyncio.sleep(0.04)
        release.set()
        await stopped.wait()
        assert stream.packet(await message(), incoming=False)[:2] == (stream.FRAME, 4)
        assert json.loads(await read_async(reader)) == dict(turn=4, complete=True, samples=960)
        assert sent == [b"Sfirst", b"X", b"Ssecond", b"N"]
        await write_async(writer, raw(2, 4, b"stale"))
        assert json.loads(await message())["error"] == "invalid_media_packet"
        writer.close()
        await writer.wait_closed()
        await task
        assert broker.finished.is_set() and not path.exists()

    asyncio.run(asyncio.wait_for(scenario(), 6))


def test_pinned_manifest_rejects_writable_or_linked_weights(tmp_path, monkeypatch):
    import hashlib
    import sys
    from pathlib import Path

    from ai_station_runner import avatar_runtime as runtime

    assert (
        hashlib.sha256(
            Path(runtime.__file__).with_name("recipes").joinpath("avatar-voice-v1.json").read_bytes()
        ).hexdigest()
        == runtime.MANIFEST
    )
    model = tmp_path / "small"
    model.mkdir()
    weights = model / "model.bin"
    weights.write_bytes(b"model")
    recipe = tmp_path / "recipes"
    recipe.mkdir()
    body = json.dumps({"small": {"model.bin": [5, hashlib.sha256(b"model").hexdigest()]}}).encode()
    (recipe / "avatar-voice-v1.json").write_bytes(body)
    monkeypatch.setattr(runtime, "__file__", str(tmp_path / "runtime.py"))
    monkeypatch.setattr(runtime, "MANIFEST", hashlib.sha256(body).hexdigest())
    options = dict(
        root=str(tmp_path),
        voice_python=str(Path(sys.executable).resolve()),
        recognizer_python=str(Path(sys.executable).resolve()),
    )
    with pytest.raises(ValueError):
        runtime.resolve(options)
    weights.chmod(0o400)
    assert runtime.resolve(options, verify=True)[0]["small"] == model
    weights.chmod(0o600)
    weights.write_bytes(b"other")
    weights.chmod(0o400)
    with pytest.raises(ValueError):
        runtime.resolve(options, verify=True)
    target = weights.rename(tmp_path / "elsewhere")
    weights.symlink_to(target)
    with pytest.raises(ValueError):
        runtime.resolve(options)


def test_speech_windows_have_private_lookahead_and_no_partial_samples():
    from ai_station_runner.avatar_lips import window

    for n in range(1, 9):
        audio = bytes(1920 * n)
        assert window(b"S" + bytes([min(n, 4)]) + audio) == (True, min(n, 4), audio)
        assert window(b"C" + bytes([min(n, 4)]) + audio) == (False, min(n, 4), audio)
    for packet in [
        b"",
        b"S",
        b"P\x01" + bytes(1920),
        b"S\0",
        b"S\x04" + bytes(1920),
        b"S\x01" + bytes(1922),
        b"S\x04" + bytes(1920 * 9),
    ]:
        with pytest.raises(ValueError):
            window(packet)


def test_speech_controls_follow_shape_and_relax_in_silence():
    from ai_station_runner.avatar_lips import SHAPES, Playback, controls

    driver = Playback([], None)
    vector = [0.0] * 52
    vector[33] = vector[34] = 0.62
    vector[37] = 0.23
    jaw, rounding = controls(vector, 0.12)
    assert jaw > 0.25 and rounding > 0.7
    for _ in range(4):
        index = driver.choose(jaw, rounding)
    assert SHAPES[index][1] > 0
    vector[26] = 0.15
    vector[37] = 0
    vector[45] = vector[46] = 0.08
    closed, wide = controls(vector, 0.12)
    assert closed < jaw and wide < 0
    for _ in range(4):
        index = driver.choose(closed, wide)
    assert SHAPES[index][1] < 0
    for _ in range(4):
        index = driver.choose(*controls(vector, 0.0007))
    assert index == 0


def test_playback_uses_intact_frames_and_never_replays_lookahead_or_interrupted_audio():
    from ai_station_runner.avatar_lips import BLOCK, HISTORY, SHAPES, Playback

    clips = []

    class Fake:
        def predict(self, pcm, count):
            clips.append(pcm)
            return [(0.32, 0.75)] * count

    poses = [[object() for _ in SHAPES] for _ in range(5)]
    driver = Playback(poses, Fake())
    speech, future = b"x" * (4 * BLOCK), b"y" * (4 * BLOCK)
    frame = driver.next(b"S\x04" + speech + future)
    assert frame in poses[0][1:] and driver.next(b"N") in poses[1][1:]
    assert driver.next(b"N") in poses[2] and driver.next(b"N") in poses[3]
    assert driver.next(b"C\x04" + future) in poses[4]
    assert clips[0] == bytes(HISTORY * BLOCK) + speech + future
    assert clips[1] == bytes((HISTORY - 4) * BLOCK) + speech + future + bytes(4 * BLOCK)
    assert driver.next(b"P") is poses[0][0]
    with pytest.raises(ValueError):
        driver.next(b"N")
    assert driver.next(b"S\x01" + speech[:BLOCK]) in poses[1]
    assert clips[-1] == bytes(HISTORY * BLOCK) + speech[:BLOCK] + bytes(7 * BLOCK)


def test_expression_decoder_checks_motion_and_resamples_the_audio_clock():
    import numpy as np
    from ai_station_runner.avatar_lips import BATCH, BLOCK, HISTORY, Expressions

    output = np.zeros((1, 20, 52), dtype=np.float32)

    class Fake:
        def run(self, names, feed):
            assert names == ["blendshapes"]
            assert feed["audio_waveform"].shape == (1, 10240)
            return [output]

    driver = Expressions.__new__(Expressions)
    driver.session = Fake()
    pcm = b"\0\x20" * ((HISTORY + 2 * BATCH) * BLOCK // 2)
    output[0, :, 33:35] = np.linspace(0.0, 0.6, 20)[:, None]
    controls = list(driver.predict(pcm, BATCH))
    assert len(controls) == BATCH
    assert 0 < controls[0][0] < controls[1][0] < controls[2][0] < controls[3][0]
    output[0, 0, 0] = np.nan
    with pytest.raises(ValueError):
        list(driver.predict(pcm, 1))
    output = np.zeros((1, 20, 51), dtype=np.float32)
    with pytest.raises(ValueError):
        list(driver.predict(pcm, 1))


def test_flashhead_contract():
    params = request(mode="conversation", ram_mib=16384, speech_identity="c" * 64, renderer="flashhead-lite")
    params["voice"] = {**params["image"], "relative_path": "uploads/voice.wav"}
    params["managed_runtime"]["profile"] = "live-portrait-linux-x86-64-python312-v1"
    params["gpus"] = [3, 7]
    assert LiveRequest.model_validate(params).gpus == [3, 7]
    assert (
        LiveRequest.model_validate({**params, "recognizer": "whisper-turbo-cuda"}).recognizer
        == "whisper-turbo-cuda"
    )
    for changes in (
        {"meeting_camera": "/dev/video1"},
        {"meeting_camera": "v4l2", "renderer": None, "gpus": [3]},
        {"cpu_transcription": True},
        {"recognizer": "/untrusted"},
        {"recognizer": "whisper-turbo-cuda", "renderer": None, "gpus": [3]},
        {"gpus": [3]},
        {"gpus": [7, 7]},
        {"renderer": "path"},
        {"mode": "portrait", "speech_identity": None, "ram_mib": 12288},
    ):
        with pytest.raises(ValidationError):
            LiveRequest.model_validate({**params, **changes})


@pytest.mark.parametrize("cut", [True, False])
def test_flashhead_windowing(monkeypatch, cut):
    from ai_station_runner import flashhead_stream as flow

    async def scenario():
        sent = []
        live = True
        index = 0
        commands = []

        async def fake(child, command):
            nonlocal index
            if child == "voice":
                if command == b"X" or index == 200:
                    return b"E"
                n = min(8, (200 if cut else 29) - index)
                if not n:
                    return b"E"
                result = b"".join(bytes([i]) * 1920 for i in range(index, index + n))
                index += n
                return b"A" + result
            if command != b"N":
                commands.append((command[:1], len(command) - 1))
            return b"Fimage"

        async def emit(offset, pcm, frame):
            nonlocal live
            assert offset == len(sent) * 960 and pcm == bytes([len(sent)]) * 1920 and frame == b"Fimage"
            sent.append(offset)
            live = not cut

        monkeypatch.setattr(flow, "call", fake)
        count = await asyncio.wait_for(
            flow.speak(
                LiveBroker(secret="s", deadline_at=100, face="face", voice="voice"),
                b"words",
                lambda: live,
                emit,
            ),
            3,
        )
        assert count == 960 * (1 if cut else 29)
        if not cut:
            assert commands == [(b"S", 24 * 1920), (b"C", 5 * 1920)]

    asyncio.run(scenario())


def test_flashhead_pinned_tree(tmp_path, monkeypatch):
    import hashlib

    from ai_station_runner import flashhead_runtime as fh

    root = tmp_path / "engine"
    python = root / "env/bin/python"
    python.parent.mkdir(parents=True)
    python.write_bytes(b"fixture")
    python.chmod(0o500)
    f = root / "sdk/flash_head/job.py"
    f.parent.mkdir(parents=True)
    for folder in (root, root / "sdk", f.parent):
        folder.chmod(0o700)
    f.write_bytes(b"test")
    f.chmod(0o400)
    recipe = tmp_path / "recipes/flashhead-lite-v1.json"
    recipe.parent.mkdir()
    recipe.write_text(json.dumps({"sdk/flash_head/job.py": [4, hashlib.sha256(b"test").hexdigest()]}))
    monkeypatch.setattr(fh, "MANIFEST", hashlib.sha256(recipe.read_bytes()).hexdigest())
    monkeypatch.setattr(fh, "__file__", str(tmp_path / "fh.py"))
    assert fh.resolve(root, verify=True)[0] == root
    extra = f.with_name("extra.py")
    extra.write_bytes(b"extra")
    with pytest.raises(ValueError):
        fh.resolve(root, verify=False)
    extra.unlink()
    f.chmod(0o600)
    with pytest.raises(ValueError):
        fh.resolve(root, verify=False)
    f.write_bytes(b"fake")
    f.chmod(0o400)
    with pytest.raises(ValueError):
        fh.resolve(root, verify=True)
    f.rename(extra)
    f.symlink_to(extra)
    with pytest.raises(ValueError):
        fh.resolve(root, verify=True)


def test_turbo_recognizer_binds_libraries_and_model(tmp_path, monkeypatch):
    import hashlib
    import sys
    from pathlib import Path

    from ai_station_runner import avatar_runtime as runtime

    def sha(data):
        return hashlib.sha256(data).hexdigest()

    recipe = Path(runtime.__file__).with_name("recipes") / "avatar-turbo-v1.json"
    assert sha(recipe.read_bytes()) == runtime.TURBO_MANIFEST
    opts = dict(
        root=str(tmp_path),
        turbo=str(tmp_path),
        voice_python=str(Path(sys.executable).resolve()),
        recognizer_python=str(Path(sys.executable).resolve()),
    )
    with pytest.raises(ValueError, match="two-GPU"):
        runtime.resolve(opts)
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    monkeypatch.setattr(runtime, "__file__", str(tmp_path / "runtime.py"))
    for name, key, dirs in (
        ("voice", "MANIFEST", ["small"]),
        ("turbo", "TURBO_MANIFEST", ["turbo", "cublas"]),
    ):
        spec = {}
        for folder in dirs:
            d = tmp_path / folder
            d.mkdir(mode=0o700)
            part = d / "item"
            part.write_bytes(b"test")
            part.chmod(0o400)
            spec[folder] = {"item": [4, sha(b"test")]}
        body = json.dumps(spec).encode()
        (recipes / f"avatar-{name}-v1.json").write_bytes(body)
        monkeypatch.setattr(runtime, key, sha(body))
    result, identity = runtime.speech(opts, verify=True)
    assert result["turbo"] == tmp_path / "turbo"
    assert runtime.speech({**opts, "turbo": ""}, verify=False)[1] != identity
    lib = result["cublas"] / "item"
    lib.chmod(0o600)
    with pytest.raises(ValueError):
        runtime.speech(opts, verify=False)
    lib.write_bytes(b"fake")
    lib.chmod(0o400)
    with pytest.raises(ValueError):
        runtime.speech(opts, verify=True)
    dest = lib.rename(tmp_path / "escape")
    lib.symlink_to(dest)
    with pytest.raises(ValueError):
        runtime.speech(opts, verify=False)


def test_meeting_presents_only_recent_renderer_frames_on_the_browser_clock(monkeypatch):
    sent = []

    async def write(target, data):
        sent.append(data)

    async def run():
        frames = stream.MeetingFrames(object())
        for n in range(165):
            frames.offer(bytes([n]))
        await frames.present(1)
        await frames.present(100)
        await frames.present(99)
        await frames.present(165)
        await frames.present(165, label=False)
        assert sent == [bytes([1, 99]), bytes([1, 164]), bytes([0, 164])]
        with pytest.raises(ValueError, match="Unknown"):
            await frames.present(166)
        with pytest.raises(ValueError, match="Excessive"):
            for _ in range(60):
                await frames.present(165)

    monkeypatch.setattr(stream, "write_async", write)
    assert stream.packet(raw(5, turn=0, data=(2).to_bytes(4, "big")), incoming=True)[0] == stream.PRESENT
    asyncio.run(run())


def test_listening_gestures_return_to_rest_and_blink():
    from ai_station_runner.avatar_listening import FRAMES, GESTURES, motion, next_rest

    start = 0
    for gesture in GESTURES:
        duration = gesture[0]
        poses = [motion(gesture, i) for i in range(duration + 1)]
        assert poses[0] == poses[-1] == (0,) * 6
        assert next_rest(start) == start
        assert next_rest(start + 1) == (start + duration) % FRAMES
        assert 4 <= sum(p[3] > 0.05 for p in poses) <= 8
        assert max(p[3] for p in poses) > 0.88
        assert max(p[-1] for p in poses) > 0.99
        assert max(abs(p[1]) for p in poses) > 1
        assert max(abs(p[0] - q[0]) for p, q in zip(poses, poses[1:], strict=False)) < 0.24
        start += duration


def test_listening_during_recognition_and_synthesis(monkeypatch):
    from ai_station_runner import flashhead_stream
    from ai_station_runner.avatar_listening import FRAMES

    async def scenario():
        sent = asyncio.Queue()
        started = asyncio.Event()
        recognized = asyncio.Event()
        preparing = asyncio.Event()
        speak = asyncio.Event()
        reader = asyncio.StreamReader()
        jpeg = b"\xff\xd8\xffimage\xff\xd9"
        idle = [b"F" + jpeg, b"F" + jpeg.replace(b"image", b"breath")] * (FRAMES // 2)
        broker = LiveBroker(
            secret="key", deadline_at=time.time() + 9, recognizer="asr", flashhead=True, listening=idle
        )

        async def send(writer, data):
            sent.put_nowait(data)

        async def hear(child, data, timeout):
            assert child == "asr"
            started.set()
            await recognized.wait()
            return b"THello"

        async def voice(broker, body, current, emit, more):
            preparing.set()
            await speak.wait()
            await emit(0, bytes(1920), b"F" + jpeg)
            return 960

        async def frames(kind, count):
            result = []
            while len(result) < count:
                msg = await sent.get()
                if not msg.startswith(b"{"):
                    packet = stream.packet(msg, incoming=False)
                    if packet[0] == kind:
                        result.append(packet[2])
            return result

        def submit(data):
            reader.feed_data(len(data).to_bytes(4, "big") + data)

        monkeypatch.setattr(stream, "write_async", send)
        monkeypatch.setattr(stream, "call", hear)
        monkeypatch.setattr(flashhead_stream, "speak", voice)
        task = asyncio.create_task(stream.converse(broker, reader, None, "asr"))
        try:
            submit(raw(1, 1, b"pl" + bytes(6400)))
            await started.wait()
            assert len(set(await frames(stream.IDLE, 3))) == 2
            recognized.set()
            submit(raw(2, 2, b"answer"))
            await preparing.wait()
            assert len(set(await frames(stream.IDLE, 3))) == 2
            speak.set()
            assert await frames(stream.FRAME, 1) == [bytes(1920) + jpeg]
            assert len(set(await frames(stream.IDLE, 3))) == 2
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(asyncio.wait_for(scenario(), 4))


def test_speaker_status_has_no_turn_or_stream_identity(monkeypatch):
    async def scenario():
        output = asyncio.Queue()
        status = asyncio.StreamReader()
        broker = LiveBroker(
            secret="key",
            deadline_at=time.time() + 9,
            recognizer="asr",
            meeting=object(),
            meeting_status=status,
            flashhead=True,
            listening=[b"F\xff\xd8\xffimage\xff\xd9"],
        )

        async def send(writer, data):
            if data.startswith(b"{"):
                output.put_nowait(json.loads(data))

        monkeypatch.setattr(stream, "write_async", send)
        task = asyncio.create_task(stream.converse(broker, asyncio.StreamReader(), None, "asr"))
        try:
            for state in ("disconnected", "connected", "unknown"):
                status.feed_data(("speaker " + state + "\n").encode())
                assert await output.get() == {"turn": 0, "meeting_speaker": state}
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            assert task.cancelled()

    asyncio.run(asyncio.wait_for(scenario(), 3))


def test_speech_continuation_shares_a_render_window_and_clock(monkeypatch):
    from ai_station_runner import flashhead_stream as flow

    async def scenario():
        active = iter(
            [
                b"A" + b"a" * flow.BLOCK * 8,
                b"E",
                b"A" + b"b" * flow.BLOCK * 8,
                b"A" + b"b" * flow.BLOCK * 8,
                b"A" + b"b" * flow.BLOCK * 2,
                b"E",
            ]
        )
        commands = []
        face = []
        sent = []
        continuations = iter([b"second", None])

        async def next_phrase():
            return next(continuations, None)

        async def fake(child, command):
            if child == "voice":
                commands.append(command)
                return next(active)
            if command != b"N":
                face.append(command)
            return b"Fimage"

        async def emit(offset, pcm, frame):
            assert offset == len(sent) * 960
            sent.append(pcm)

        monkeypatch.setattr(flow, "call", fake)
        count = await flow.speak(
            LiveBroker(secret="s", deadline_at=100, face="face", voice="voice"),
            b"first",
            lambda: True,
            emit,
            next_phrase,
        )
        assert count == 26 * 960
        assert commands == [b"Sfirst", b"N", b"Csecond", b"N", b"N", b"N"]
        assert sent == [b"a" * flow.BLOCK] * 8 + [b"b" * flow.BLOCK] * 18
        assert face == [b"S" + b"".join(sent[:24]), b"C" + b"".join(sent[24:])]

    asyncio.run(asyncio.wait_for(scenario(), 3))


def test_flashhead_interrupt_discards_queued_continuation(monkeypatch):
    from ai_station_runner import flashhead_stream

    async def scenario():
        reader = asyncio.StreamReader()
        notices = asyncio.Queue()
        seen = []

        def submit(data):
            reader.feed_data(len(data).to_bytes(4, "big") + data)

        async def send(writer, data):
            if data.startswith(b"{"):
                notices.put_nowait(json.loads(data))

        async def voice(broker, body, current, emit, more):
            while body == b"first" and current():
                await asyncio.sleep(0)
            seen.append((body, current(), await more()))
            return 0

        broker = LiveBroker(
            secret="s",
            deadline_at=time.time() + 9,
            recognizer="asr",
            flashhead=True,
            listening=[b"F\xff\xd8\xffimage\xff\xd9"],
        )
        monkeypatch.setattr(stream, "write_async", send)
        monkeypatch.setattr(flashhead_stream, "speak", voice)
        task = asyncio.create_task(stream.converse(broker, reader, None, "asr"))
        try:
            submit(raw(2, 1, b"first"))
            assert await notices.get() == {"turn": 1, "can_append": True}
            submit(raw(6, 1, b"stale"))
            submit(raw(3, 2))
            submit(raw(2, 3, b"fresh"))
            assert await notices.get() == {"turn": 3, "can_append": True}
            assert (await notices.get())["complete"]
            assert seen == [(b"first", False, None), (b"fresh", True, None)]
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    asyncio.run(asyncio.wait_for(scenario(), 3))


def test_flashhead_continuation_recovers_quality_with_buffered_headroom():
    from ai_station_runner.flashhead_stream import continuation_mode

    assert continuation_mode(0.94, 0.8) == b"C"
    assert continuation_mode(0.93, 1.22) == b"Q"
    assert continuation_mode(0.44, 0.8) == b"Q"
    assert continuation_mode(2.42, 1.22) == b"C"
    assert continuation_mode(1.13, 0.77) == b"C"


def test_long_reply_offsets_are_output_only():
    tail = bytes(stream.SAMPLES * 2) + b"\xff\xd8\xffx\xff\xd9"
    offset = 90 * stream.RATE
    assert stream.packet(raw(stream.FRAME, data=tail, offset=offset), incoming=False)[2] == tail
    with pytest.raises(ValueError):
        stream.packet(raw(stream.APPEND, data=b"text", offset=offset), incoming=True)
    with pytest.raises(ValueError):
        stream.packet(raw(stream.FRAME, data=tail, offset=stream.MAX_REPLY_SAMPLES + 1), incoming=False)


@pytest.mark.parametrize("overrun", [False, True])
def test_flashhead_reserves_each_following_phrase_before_ack(monkeypatch, overrun):
    from ai_station_runner import flashhead_stream as flow

    async def scenario():
        # Use tiny budgets to exercise a full reply without sleeping for minutes.
        monkeypatch.setattr(flow, "MAX_PHRASE_SAMPLES", 8 * stream.SAMPLES)
        monkeypatch.setattr(flow, "MAX_REPLY_SAMPLES", 17 * stream.SAMPLES)
        prompts = []
        offered = []

        async def fake(child, command):
            if child == "face":
                return b"Fimage"
            if command == b"N":
                return b"A" + bytes(flow.BLOCK) if overrun else b"E"
            prompts.append(command)
            return b"A" + bytes(flow.BLOCK * 8)

        async def more():
            offered.append(True)
            return b"next"

        async def emit(offset, pcm, frame):
            pass

        monkeypatch.setattr(flow, "call", fake)
        broker = LiveBroker(secret="s", deadline_at=100, face="face", voice="voice")
        run = flow.speak(broker, b"start", lambda: True, emit, more)
        if overrun:
            with pytest.raises(ExceptionGroup) as failure:
                await run
            assert failure.value.subgroup(ValueError) and "phrase budget" in str(failure.value.exceptions[0])
            assert not offered
        else:
            assert await run == 16 * stream.SAMPLES
            assert prompts == [b"Sstart", b"Cnext"]
            assert len(offered) == 1

    asyncio.run(asyncio.wait_for(scenario(), 2))


def test_private_voice_anchor_is_bounded_and_reset_between_replies(monkeypatch):
    import sys
    from types import SimpleNamespace

    from ai_station_runner.avatar_voice import MAX_PATCHES, ReplyVoice

    class Features:
        def squeeze(self, dimension):
            assert dimension == 0
            return self

        def float(self):
            return self

        def cpu(self):
            return self

    def join(values, dim):
        assert values == list(range(9)) and dim == 1
        return Features()

    monkeypatch.setitem(sys.modules, "torch", SimpleNamespace(cat=join))
    reference = {"ref_audio_feat": object()}
    merged = []

    def merge(base, words, features):
        assert base is reference and isinstance(features, Features)
        merged.append(words)
        return {**base, "prompt_text": words, "audio_feat": features}

    model = SimpleNamespace(merge_prompt_cache=merge)
    voice = ReplyVoice(reference)
    for count in (0, 7, MAX_PATCHES):
        voice.remember(model, "partial", list(range(count)))
        assert voice.prompt is reference
    voice.remember(model, "Opening.  ", list(range(9)))
    first = voice.prompt
    assert first["ref_audio_feat"] is reference["ref_audio_feat"]
    voice.remember(model, "Next.", list(range(12)))
    assert voice.prompt is first and merged == ["Opening. "]
    voice.reset()
    assert voice.prompt is reference and "prompt_text" not in reference
