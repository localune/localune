"""Assemble picture before publishing any cut. Inputs are owned immutable Library records."""

import json
import shutil
import tempfile
import time
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import Field, StrictInt
from sqlalchemy import select

from app.artifacts import PendingArtifactFiles, adopt_existing, register_file
from app.config import get_settings
from app.creative_sessions import Fields
from app.db import utcnow
from app.episode_cut import chapter_cues, render, verified_media
from app.episode_direction import treatment
from app.episode_join import concatenate, editorial_packet, inputs, organize
from app.events import append_event
from app.models import Artifact, Run
from app.paths import artifact_relative, safe_join
from app.permissions import require
from app.run_transactions import RunStopped
from app.runs import create_run, create_task, transition
from app.state import TERMINAL, RunStatus
from app.studio_episodes import NAME, PERMS, children, writer
from app.studio_materials import source_snapshot
from app.task_control import lock_task


class Insert(Fields):
    cut: StrictInt = Field(ge=0, le=3)
    artifact_id: UUID
    start: StrictInt = Field(ge=0, le=108000)
    frames: StrictInt = Field(ge=15, le=450)
    offset: StrictInt = Field(ge=0, le=18000)
    center: float = Field(default=0.5, ge=0, le=1, allow_inf_nan=False)
    credit: str = Field(min_length=1, max_length=64, pattern=r"^[^\r\n]+$")


def snapshot(session, identity, owner):
    source = source_snapshot(session, identity, complete=True)
    if source["kind"] != "video" or session.get(Artifact, str(identity)).owner_id != owner:
        raise ValueError("Choose owned footage")
    return source


def enqueue(session, episode, *, inserts=(), directions=None):
    """Internal one-time upgrade of a legacy episode. No client-supplied paths."""
    if episode.executor_type != NAME or episode.status != "succeeded":
        raise ValueError("Choose a finished episode")
    lock_task(session, episode.task)
    session.refresh(episode)
    previous = episode.metadata_json.get("picture_revision")
    if previous:
        existing = session.get(Run, previous)
        if (
            not existing
            or existing.owner_id != episode.owner_id
            or existing.parameters["episode_id"] != episode.id
        ):
            raise ValueError("Invalid previous edit")
        if existing.status not in TERMINAL or existing.status == "succeeded":
            return existing
    originals = [snapshot(session, i, episode.owner_id) for i in episode.metadata_json["outputs"][:-1]]
    if not 2 <= len(originals) <= 4 or len(inserts) > 120:
        raise ValueError("Invalid edit size")
    extra = []
    for spec in inserts:
        item = Insert.model_validate(spec)
        if item.cut >= len(originals):
            raise ValueError("Unknown cut")
        extra.append(
            {**item.model_dump(mode="json"), "source": snapshot(session, item.artifact_id, episode.owner_id)}
        )
    if any(session.get(Artifact, x["artifact_id"]).metadata_json.get("visual_edit") for x in originals):
        raise ValueError("Do not stamp captions twice")
    task = create_task(
        session,
        title="Picture edit · " + episode.metadata_json["title"],
        prompt="Re-edit the selected episode and shorts with the original sound.",
        capability=PictureRevision.name,
    )
    job = create_run(
        session,
        task,
        run_type="video",
        executor_type=PictureRevision.name,
        capability=PictureRevision.name,
        execution_target="container",
        permissions=PERMS,
        parameters={
            "episode_id": episode.id,
            "originals": originals,
            "directions": directions or {},
            "inserts": extra,
            "execution_deadline_at": (utcnow() + timedelta(hours=4)).isoformat(),
        },
    )
    episode.metadata_json = {**episode.metadata_json, "picture_revision": job.id}
    return job


def timelines(session, episode, packet, root, directions, check):
    config = episode.parameters["episode"]
    cuts = [[]]
    for index, (part, production) in enumerate(zip(packet["parts"], children(session, episode), strict=True)):
        check()
        if part["vertical"]:
            cuts.append([])
        for i, beat in enumerate(part["beats"]):
            if row := directions.get(f"{index}/{i}"):
                beat.update(treatment(beat["line"], row))
        cues = chapter_cues(session, root, production, part, config["channel"], index, config.get("portrait"))
        if sum(c.frames for c in cues) != episode.metadata_json["clips"][index]["frames"]:
            raise ValueError("A chapter has drifted from its recorded clock")
        cuts[-1].extend(cues)
    if len(cuts) != config["shorts"] + 1:
        raise ValueError("Wrong number of cuts")
    return cuts


@contextmanager
def input_movie(root, work, refs, i, check):
    if len(refs) == 1:
        with verified_media(root, refs[0]) as source:
            yield source
    else:
        with (work / f"joined-{i}.mp4").open("xb+") as temp:
            concatenate(inputs(refs, root), temp, check)
            temp.seek(0)
            yield temp


def save_cut(session, run, root, pending, output, parents, report, title):
    key = str(uuid4())
    relative = artifact_relative(key, ".mp4")
    dest = safe_join(root, relative)
    if dest != root / relative:
        raise ValueError("Invalid movie destination")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with pending.create(key, dest) as target, output.open("rb") as src:
        shutil.copyfileobj(src, target, 1024**2)
    item = adopt_existing(
        session,
        artifact_id=key,
        relative_path=relative,
        artifact_type="video",
        mime_type="video/mp4",
        original_filename=output.name,
        run_id=run.id,
        metadata={**report, "library_role": "final"},
        parent_artifact_ids=list(dict.fromkeys(parents)),
    )
    item.title = title[:200]
    return item


def finish(session, run, episode, editor, clips, run_ids, check):
    root = get_settings().data_dir.resolve()
    upgrading = run.id != episode.id
    claim = run.worker_id, run.claimed_at
    packet = editorial_packet(editor, clips)
    # Never mutate the saved writer record, including failed revision attempts.
    packet = json.loads(json.dumps(packet))
    if not upgrading:
        from app.episode_screening import apply

        apply(session, episode, packet)
    extra = run.parameters.get("inserts", []) if upgrading else []
    if upgrading:
        sources = [[ref] for ref in run.parameters["originals"]]
    else:
        sources = [[]]
        for part, clip in zip(packet["parts"], clips, strict=True):
            if part["vertical"]:
                sources.append([])
            sources[-1].append(clip)
    titles = [packet["title"], *["Short · " + p["title"] for p in packet["parts"] if p["vertical"]]]
    staging = safe_join(root, "runs/" + run.id)
    if staging != root / "runs" / run.id:
        raise ValueError("Invalid work path")
    staging.mkdir(mode=0o700, parents=True, exist_ok=True)
    pending = PendingArtifactFiles()
    committed = False
    try:
        with tempfile.TemporaryDirectory(dir=staging) as folder:
            work = Path(folder)
            cuts = timelines(
                session,
                episode,
                packet,
                root,
                run.parameters.get("directions", {}) if upgrading else {},
                check,
            )
            if not upgrading:
                from app.episode_review import approved, place, verified_record

                stock = approved(session, episode, editor)
                bindings = {r["artifact_id"]: verified_record(session, editor, r) for r in stock}
                extra = [{**entry, "source": bindings[entry["artifact_id"]]} for entry in place(cuts, stock)]
                packet["archive_reviewed"] = bool(episode.metadata_json.get("archive_review"))
                packet["review"] = (
                    "Generated illustrations, synthetic speech and music. Check the original sources, rights, credits and context of each insert before publishing."
                )
            session.commit()
            results = []
            for i, (cues, refs) in enumerate(zip(cuts, sources, strict=True)):
                check(True)
                inserts = sorted([row for row in extra if row["cut"] == i], key=lambda row: row["start"])
                output = work / ("episode.mp4" if i == 0 else f"short-{i}.mp4")
                with input_movie(root, work, refs, i, check) as source:
                    report = render(source, output, cues, check, short=i > 0, root=root, inserts=inserts)
                parents = [x["artifact_id"] for x in refs + inserts]
                results.append((output, parents, report))
                append_event(
                    session,
                    run.id,
                    "episode.picture",
                    {"cut": i, "frames": report["frames"], "captions": report["caption_groups"]},
                )
                session.commit()
            check(True)
            if upgrading:
                lock_task(session, episode.task)
            lock_task(session, run.task)
            session.refresh(run)
            session.refresh(episode)
            if (
                (run.worker_id, run.claimed_at) != claim
                or run.status != "running"
                or run.task.metadata_json.get("stop_requested_at")
            ):
                raise RunStopped()
            if upgrading and (
                episode.metadata_json.get("picture_revision") != run.id
                or episode.metadata_json["outputs"][:-1] != [r[0]["artifact_id"] for r in sources]
            ):
                raise ValueError("Original cut changed during editing")
            for ref in [r for group in sources for r in group] + [s["source"] for s in extra]:
                current = source_snapshot(session, ref["artifact_id"], complete=True)
                if session.get(Artifact, ref["artifact_id"]).owner_id != run.owner_id:
                    raise ValueError("A take changed ownership")
                if any(ref[k] != val for k, val in current.items()):
                    raise ValueError("A take changed during editing")
            outputs = []
            for title, (output, parents, report) in zip(titles, results, strict=True):
                item = save_cut(
                    session,
                    run,
                    root,
                    pending,
                    output,
                    parents,
                    report,
                    title + (" · Picture edit" if upgrading else ""),
                )
                outputs.append(item.id)
            packet["cutaways"] = [{k: v for k, v in item.items() if k != "source"} for item in extra]
            path = work / "editorial-notes.json"
            path.write_text(json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8")
            notes = register_file(
                session,
                source=path,
                artifact_type="json",
                mime_type="application/json",
                original_filename=path.name,
                run_id=run.id,
                pending_files=pending,
                metadata={"library_role": "final"},
                parent_artifact_ids=list(outputs),
            )
            notes.title = "Sources & script · " + packet["title"]
            outputs.append(notes.id)
            session.flush()
            if upgrading:
                prior = episode.metadata_json["outputs"]
                for key in prior:
                    old = session.get(Artifact, key, populate_existing=True)
                    if (
                        old
                        and old.owner_id == run.owner_id
                        and not old.notes
                        and not old.library_updated_at
                        and old.metadata_json.get("library_role") == "final"
                    ):
                        old.metadata_json = {**old.metadata_json, "library_role": "working"}
                        old.library_updated_at = utcnow()
                        append_event(session, old.run_id, "artifact.library_updated", {"artifact_id": key})
                episode.metadata_json = {**episode.metadata_json, "before_picture": prior, "outputs": outputs}
            else:
                organize(session, run_ids, session.get(Artifact, outputs[0]))
            run.metadata_json = {
                **run.metadata_json,
                "outputs": outputs,
                "archive_used": len(extra),
                "archive_video_frames": [
                    sum(
                        item["frames"] for item in extra if item["cut"] == i and item.get("medium") == "video"
                    )
                    for i in range(len(cuts))
                ],
                "archive_seconds": round(sum(item["frames"] for item in extra) / 30, 1),
            }
            transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
            if not upgrading:
                from app.episode_cover import enqueue as queue_cover

                session.flush()
                queue_cover(session, episode)
            session.commit()
            committed = True
    finally:
        if not committed:
            session.rollback()
            pending.discard_uncommitted(
                set(session.scalars(select(Artifact.id).where(Artifact.id.in_(pending.artifact_ids))))
            )
        pending.close()


class PictureRevision:
    name = "studio_episode_picture"

    def execute(self, session, run):
        for perm in PERMS:
            require(run.effective_permissions, perm)
        claim = run.worker_id, run.claimed_at
        last = 0

        def check(force=False):
            nonlocal last
            if not force and time.monotonic() - last < 0.7:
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

        try:
            check(True)
            transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
            episode = session.get(Run, run.parameters["episode_id"])
            if not (
                episode
                and episode.owner_id == run.owner_id
                and episode.executor_type == NAME
                and episode.status == "succeeded"
                and episode.metadata_json["picture_revision"] == run.id
            ):
                raise ValueError("Episode identity changed")
            transition(session, run, RunStatus.RUNNING, event_type="executor.started")
            session.commit()
            finish(session, run, episode, writer(session, episode), episode.metadata_json["clips"], [], check)
        except RunStopped:
            session.rollback()
        return "done"
