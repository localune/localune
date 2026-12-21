"""Render retries stay inside a single isolated job. No actual media in unit tests."""

import json
import subprocess

import pytest
from ai_station_runner import motion_container as renderer


def diagnostic(*failures, retryable=True):
    return "[WARN] Video extraction produced typed source failures " + json.dumps(
        dict(
            code="VIDEO_EXTRACTION_FAILED",
            retryable=retryable,
            failures=[dict(kind=k, count=1) for k in failures],
        )
    )


@pytest.mark.parametrize(
    "line",
    [
        "ffmpeg_timeout",
        diagnostic(),
        diagnostic("disk_full"),
        diagnostic("ffmpeg_timeout", "invalid_media"),
        diagnostic("ffmpeg_timeout", retryable=False),
        diagnostic("ffmpeg_timeout").split("{")[0] + "{",
    ],
)
def test_failure_has_to_be_explicit_and_transient(line):
    assert not renderer.retryable_extraction(line)


@pytest.mark.parametrize("codes,success", [([0], True), ([1, 0], True), ([1, 1], False), ([-15], False)])
def test_retry_keeps_inputs_budget_and_does_not_publish_partial(tmp_path, monkeypatch, codes, success):
    calls = []
    times = iter([100, 100, 403])
    monkeypatch.setattr(renderer, "time", type("Clock", (), {"monotonic": lambda: next(times)}))

    def run(command, *, env, stderr, timeout):
        from pathlib import Path

        calls.append(command[command.index("--workers") + 1])
        assert command[3] == str(tmp_path)
        assert timeout == [3300, 2997][len(calls) - 1]
        code = codes[len(calls) - 1]
        Path(command[command.index("--output") + 1]).write_bytes(b"partial" if code else b"verified later")
        stderr.write((diagnostic("ffmpeg_timeout", "ffmpeg_transient") + "\ntrace\n").encode())
        return subprocess.CompletedProcess(command, code)

    monkeypatch.setattr(subprocess, "run", run)
    output = tmp_path / "render.mp4"
    args = (tmp_path, output, {"TMPDIR": str(tmp_path)})
    if success:
        assert renderer.render_video(*args) == len(codes)
        assert output.read_bytes() == b"verified later"
    else:
        with pytest.raises(subprocess.CalledProcessError):
            renderer.render_video(*args)
    assert calls == ["2", "1"][: len(codes)]


def test_ffmpeg_budget_is_packaged_in_both_image_paths():
    import io
    import tarfile

    from ai_station_runner.motion_image import RESOURCE
    from ai_station_runner.motion_prepare_plan import COMMANDS, source_archive

    name = "opt/ai-station/ai_station_runner/motion_ffmpeg.sh"
    with tarfile.open(fileobj=io.BytesIO(source_archive("runtime"))) as archive:
        script = archive.extractfile(name).read()
    assert b'exec /usr/bin/ffmpeg -cpucount 1 -filter_threads 1 -filter_complex_threads 1 "$@"' in script
    mode = "chmod 0555 /" + name
    assert mode in COMMANDS["runtime"][-1]
    assert mode in (RESOURCE / "Dockerfile").read_text()
