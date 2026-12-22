"""Rebuild episode sound from owned original takes without regenerating the film."""

import hashlib
import os
import shutil
import stat
import tempfile
import time
import wave
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.artifacts import PendingArtifactFiles, adopt_existing, open_artifact_file
from app.config import get_settings
from app.db import utcnow
from app.events import append_event
from app.models import Artifact, Run
from app.paths import artifact_relative, safe_join
from app.permissions import require
from app.run_transactions import RunStopped
from app.runs import create_run, create_task, transition
from app.state import TERMINAL, RunStatus
from app.studio_episodes import NAME, PERMS, children, writer
from app.studio_mastering import master_wave
from app.studio_pcm import RATE, SAMPLES_PER_FRAME, mix
from app.studio_production import all_runs
from app.studio_schema import Storyboard
from app.studio_soundtrack import audio_source
from app.task_control import lock_task
from app.voice_level import checked_source
from app.voice_level_dsp import PROFILE, PROFILES, level_wave, mux_voice


def enqueue(session, episode):
    if not episode or episode.executor_type != NAME or episode.status != "succeeded":
        raise HTTPException(409, "Choose a finished episode")
    lock_task(session, episode.task)
    session.refresh(episode)
    previous = episode.metadata_json.get("sound_revision")
    if previous:
        prior = session.get(Run, previous)
        if (
            not prior
            or prior.owner_id != episode.owner_id
            or prior.parameters.get("episode_id") != episode.id
        ):
            raise HTTPException(409, "Invalid sound revision")
        if prior.status not in TERMINAL or prior.status == "succeeded":
            return prior
    outputs = episode.metadata_json["outputs"][:-1]
    if not 2 <= len(outputs) <= 4:
        raise HTTPException(409, "Incomplete episode")
    originals = [checked_source(session, i)[1] for i in outputs]
    task = create_task(
        session,
        title="Refresh sound · " + episode.metadata_json["title"],
        prompt="Rebuild the soundtrack from the original voice takes and score.",
        capability=SoundRevision.name,
    )
    run = create_run(
        session,
        task,
        run_type="video",
        executor_type=SoundRevision.name,
        capability=SoundRevision.name,
        execution_target="container",
        permissions=PERMS,
        parameters={
            "episode_id": episode.id,
            "originals": originals,
            "profile": PROFILE,
            "execution_deadline_at": (utcnow() + timedelta(hours=1)).isoformat(),
        },
    )
    episode.metadata_json = {**episode.metadata_json, "sound_revision": run.id}
    return run


def staged_copy(root, relative, dest, sha, limit, check):
    path = safe_join(root, relative)
    if path != root / relative or not relative.startswith("artifacts/"):
        raise ValueError("Invalid media path")
    digest = hashlib.sha256()
    with open_artifact_file(path) as src, dest.open("xb") as target:
        info = os.fstat(src.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 1 <= info.st_size <= limit:
            raise ValueError("Unexpected media file")
        while data := src.read(1024**2):
            check()
            if target.tell() + len(data) > info.st_size:
                raise ValueError("Media changed during read")
            digest.update(data)
            target.write(data)
        if digest.hexdigest() != sha or target.tell() != info.st_size:
            raise ValueError("Original media unavailable or changed")
    return dest


def restore_part(settings, work, raw, check):
    """Retain the original edit clock, including measured pauses."""
    plan = Storyboard.model_validate(settings["storyboard"])
    voices = {int(k): v for k, v in settings["voices"].items()}
    music = settings["music"]
    paths = {}
    for i, voice in voices.items():
        check()
        output = work / f"voice-{i}.wav"
        report = level_wave(raw(voice, work / f"original-{i}.wav"), output, check)
        if any(report[k] != voice[k] for k in ("samples", "sample_rate", "channels")):
            raise ValueError("The original voice does not match the recorded shot clock")
        paths[voice["artifact_id"]] = output
    if music:
        paths[music["artifact_id"]] = raw(music, work / "music.wav")

    def opened(stack, s):
        return stack.enter_context(paths[s["artifact_id"]].open("rb"))

    req = settings["request"]
    premaster = work / "premaster.wav"
    mix(
        plan,
        voices,
        music,
        opened,
        work / "bus.f32",
        premaster,
        music_gain=req["music_gain"],
        duck=req["duck"],
        check=check,
    )
    result = work / "final.wav"
    meter = master_wave(premaster, result, check)
    if meter["samples"] != plan.frames * SAMPLES_PER_FRAME:
        raise ValueError("The chapter timing changed")
    return result, meter


def chapter(session, run, primary, work, check):
    members = {r.id: r for r in all_runs(session, primary) if r.status == "succeeded"}
    (sound,) = [r for r in members.values() if r.executor_type == "studio_soundtrack"]
    settings = sound.parameters
    root = get_settings().data_dir.resolve()

    def raw(binding, dest):
        key = binding["artifact_id"]
        observed = audio_source(session, key, verify=True, measure_pauses="padding_frames" in binding)
        item = session.get(Artifact, key)
        if observed != binding or item.owner_id != run.owner_id or item.run_id not in members:
            raise ValueError("Original performance does not belong to this chapter")
        if binding == settings["music"]:
            return staged_copy(
                root, binding["relative_path"], dest, binding["sha256"], binding["size_bytes"], check
            )
        receipt = item.metadata_json.get("audio_leveling", {})
        if members[item.run_id].executor_type != "chatterbox" or receipt.get("profile") not in PROFILES:
            raise ValueError("Missing original speech receipt")
        relative = artifact_relative(str(UUID(item.run_id)), ".wav")
        return staged_copy(root, relative, dest, receipt["source_sha256"], 64 * 1024**2, check)

    result, report = restore_part(settings, work, raw, check)
    return result, report, sound


def join_pcm(sources, output, check):
    count = 0
    with output.open("xb") as handle, wave.open(handle, "wb") as target:
        target.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        for path in sources:
            with wave.open(str(path), "rb") as track:
                if track.getparams()[:3] != (2, 2, RATE):
                    raise ValueError("Unexpected soundtrack format")
                start = count
                while data := track.readframes(65536):
                    check()
                    target.writeframesraw(data)
                    count += len(data) // 4
                if count - start != track.getnframes():
                    raise ValueError("Incomplete soundtrack")
    return count


class SoundRevision:
    name = "studio_episode_audio"

    def execute(self, session, run):
        for perm in PERMS:
            require(run.effective_permissions, perm)
        claim = run.worker_id, run.claimed_at
        last = 0

        def check(force=False):
            nonlocal last
            if not force and time.monotonic() - last < 0.5:
                return
            last = time.monotonic()
            session.refresh(run)
            if (run.worker_id, run.claimed_at) != claim or run.status in TERMINAL:
                raise RunStopped()
            if run.status == "cancel_requested":
                transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
                session.commit()
                raise RunStopped()
            session.commit()

        pending = PendingArtifactFiles()
        committed = False
        try:
            check(True)
            transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
            episode = session.get(Run, run.parameters["episode_id"])
            originals = run.parameters["originals"]
            if not (
                episode
                and episode.owner_id == run.owner_id
                and episode.status == "succeeded"
                and episode.metadata_json["sound_revision"] == run.id
                and run.parameters["profile"] == PROFILE
                and episode.metadata_json["outputs"][:-1] == [row["id"] for row in originals]
            ):
                raise ValueError("Episode identity changed")
            parts = writer(session, episode).metadata_json["parts"]
            transition(session, run, RunStatus.RUNNING, event_type="executor.started")
            session.commit()
            root = get_settings().data_dir.resolve()
            staging = safe_join(root, "runs/" + run.id)
            if staging != root / "runs" / run.id:
                raise ValueError("Invalid work path")
            staging.mkdir(mode=0o700, parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=staging) as folder:
                work = Path(folder)
                cuts = [[] for _ in originals]
                bindings = []
                index = 0
                for n, (part, production) in enumerate(zip(parts, children(session, episode), strict=True)):
                    check(True)
                    if part["vertical"]:
                        index += 1
                    stage = work / str(n)
                    stage.mkdir()
                    path, report, sound = chapter(session, run, production, stage, check)
                    final = work / f"part-{n}.wav"
                    path.rename(final)
                    shutil.rmtree(stage)
                    cuts[index].append(final)
                    bindings.append(sound.parameters)
                    append_event(session, run.id, "episode.sound", {"part": n + 1, "after": report["after"]})
                results = []
                for i, (snap, sources) in enumerate(zip(originals, cuts, strict=True)):
                    item, _ = checked_source(session, snap["id"], snap)
                    if item.owner_id != run.owner_id or item.mime_type != "video/mp4":
                        raise ValueError("Unexpected episode media")
                    video = staged_copy(
                        root,
                        snap["relative_path"],
                        work / f"in-{i}.mp4",
                        snap["sha256"],
                        snap["size_bytes"],
                        check,
                    )
                    audio = work / f"cut-{i}.wav"
                    count = join_pcm(sources, audio, check)
                    if count != item.metadata_json["frames"] * SAMPLES_PER_FRAME:
                        raise ValueError("Soundtrack and picture do not match")
                    report = {
                        "sample_rate": RATE,
                        "channels": 2,
                        "samples": count,
                        "audio_start_seconds": 0.0,
                        "profile": PROFILE,
                    }
                    output = work / f"cut-{i}.mp4"
                    mux_voice(video, audio, output, report, check)
                    results.append((output, report))
                check(True)
                lock_task(session, run.task)
                session.refresh(run)
                if run.status == "cancel_requested":
                    check(True)
                if (run.worker_id, run.claimed_at) != claim or run.status != "running":
                    raise RunStopped()
                for params in bindings:
                    for binding in [*params["voices"].values(), params.get("music")]:
                        if (
                            binding
                            and audio_source(
                                session, binding["artifact_id"], measure_pauses="padding_frames" in binding
                            )
                            != binding
                        ):
                            raise ValueError("A source became unavailable")
                new = []
                auto_titles = [None, *("Short · " + part["title"] for part in parts if part["vertical"])]
                for snap, (path, report), auto_title in zip(originals, results, auto_titles, strict=True):
                    source, _ = checked_source(session, snap["id"], snap)
                    identity = str(uuid4())
                    relative = artifact_relative(identity, ".mp4")
                    destination = safe_join(root, relative)
                    if destination != root / relative:
                        raise ValueError("Invalid movie destination")
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with pending.create(identity, destination) as target, path.open("rb") as src:
                        shutil.copyfileobj(src, target, 1024**2)
                    item = adopt_existing(
                        session,
                        artifact_id=identity,
                        relative_path=relative,
                        artifact_type="video",
                        mime_type="video/mp4",
                        original_filename=path.name,
                        run_id=run.id,
                        parent_artifact_ids=[source.id],
                        metadata={
                            **{
                                k: v
                                for k, v in source.metadata_json.items()
                                if k in {"fps", "frames", "width", "height", "duration_seconds", "has_audio"}
                            },
                            "library_role": "final",
                            "sound_revision": report,
                        },
                    )
                    item.title = (
                        (source.title or source.original_filename)[:190] + " · " + PROFILE.rsplit("-", 1)[-1]
                    )
                    new.append(item.id)
                    if (
                        not source.notes
                        and source.metadata_json.get("library_role") == "final"
                        and (
                            not source.library_updated_at
                            or (
                                auto_title
                                and source.title == auto_title
                                and episode.finished_at
                                and source.library_updated_at <= episode.finished_at
                            )
                        )
                    ):
                        source.metadata_json = {**source.metadata_json, "library_role": "working"}
                        source.library_updated_at = utcnow()
                        append_event(
                            session,
                            source.run_id,
                            "artifact.library_updated",
                            {"artifact_id": source.id, "final_artifact_id": item.id},
                        )
                session.refresh(episode)
                if episode.metadata_json["sound_revision"] != run.id:
                    raise ValueError("The requested revision changed")
                episode.metadata_json = {
                    **episode.metadata_json,
                    "original_cuts": [s["id"] for s in originals],
                    "outputs": [*new, episode.metadata_json["outputs"][-1]],
                }
                run.metadata_json = {**run.metadata_json, "outputs": new}
                transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
                session.commit()
                committed = True
        except RunStopped:
            session.rollback()
        finally:
            if not committed:
                session.rollback()
                pending.discard_uncommitted(
                    set(session.scalars(select(Artifact.id).where(Artifact.id.in_(pending.artifact_ids))))
                )
            pending.close()
        return "done"
