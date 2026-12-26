"""One private pilot. No upload, social credentials or recurring jobs."""

import time
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.chat_providers import BUILTIN_KEY, snapshot_provider
from app.creation_workflows import SERIES
from app.creative_projects import Identity
from app.db import utcnow
from app.dependencies import depend_on
from app.episode_direction import moving_indices, supports_motion
from app.episode_editor import Episode, EpisodeEditor
from app.episode_join import assemble
from app.events import append_event
from app.llama import prepare_consumer
from app.models import Artifact, Conversation, Run, Task
from app.permissions import require
from app.run_transactions import RunStopped
from app.runs import create_run, create_task, mark_failed, transition
from app.state import TERMINAL, RunStatus
from app.studio_audio_production import Voice
from app.studio_cast import packaged_sample
from app.studio_materials import DB, context, create_material, digest, publish_revision, source_snapshot
from app.studio_presenter import GeneratePresenter
from app.studio_production import Produce, all_runs, create_production, registered_export_run, root_run
from app.studio_schema import Create, Shot, Storyboard, StudioOptions
from app.task_control import cancel_task, lock_task

router = APIRouter(prefix="/api/studio/episodes", tags=["Studio episodes"])
NAME = SERIES.executor
PERMS = ["filesystem_read", "workspace_write"]


def start(session, body):
    payload = body.model_dump(mode="json")
    if not payload.get("archive_groups") or not payload["archive"]:
        payload.pop("archive_groups", None)
    if payload.get("public_topic") is None:
        payload.pop("public_topic", None)
    key = "episode:" + str(body.client_request_id)
    prior = session.scalar(select(Run).where(Run.operation_key == key))
    if prior:
        original = prior.parameters["episode"]
        if "archive" not in original and "archive" not in body.model_fields_set:
            payload.pop("archive")
        if original != payload:
            raise HTTPException(409, "This episode receipt belongs to a different request")
        return prior
    provider = snapshot_provider(session, Conversation(provider=BUILTIN_KEY, model=body.model))
    if provider.get("location") != "local":
        raise HTTPException(409, "Choose a local editor")
    if body.portrait:
        from app.studio_presenter_sources import portrait_snapshot

        portrait_snapshot(session, body.portrait)
    recent = []
    for title, author in session.execute(
        select(Run.metadata_json["title"].as_string(), Run.metadata_json["editor"].as_string())
        .where(
            Run.executor_type == NAME,
            Run.status == "succeeded",
            Run.parameters["episode"]["channel"].as_string() == body.channel,
        )
        .order_by(Run.created_at.desc())
        .limit(40)
    ):
        recent.append(title)
        if author:
            headline = session.scalar(
                select(Run.metadata_json["lead"]["headline"].as_string()).where(
                    Run.id == author, Run.executor_type == EpisodeEditor.name
                )
            )
            if headline:
                recent.append(headline)
    task = create_task(
        session, title="Documentary · " + body.channel, prompt=body.remit, capability=NAME, intent=NAME
    )
    root = create_run(
        session,
        task,
        run_type="planning",
        executor_type=NAME,
        capability=NAME,
        execution_target="container",
        permissions=PERMS,
        operation_key=key,
        parameters={"episode": payload, "execution_deadline_at": (utcnow() + timedelta(days=3)).isoformat()},
        metadata={"productions": [], "clips": [], "studio_enqueue_only": True},
    )
    task.metadata_json = {**task.metadata_json, "episode_root_id": root.id}
    root.parameters = {**root.parameters, "episode_root_id": root.id}
    editor = create_run(
        session,
        task,
        run_type="planning",
        executor_type=EpisodeEditor.name,
        capability=NAME,
        execution_target="container",
        parent_run_id=root.id,
        permissions=[*PERMS, "network_read"],
        parameters={
            **provider,
            "model": body.model,
            "episode": payload,
            "recent": recent,
            "execution_deadline_at": (
                utcnow() + timedelta(hours=max(3, (body.minutes + 5) // 6))
            ).isoformat(),
        },
    )
    prepare_consumer(session, editor)
    root.metadata_json = {**root.metadata_json, "editor": editor.id}
    depend_on(session, root, editor, require_success=False)
    return root


def writer(session, root):
    run = session.get(Run, root.metadata_json["editor"])
    if not (
        run
        and run.executor_type == EpisodeEditor.name
        and run.task_id == root.task_id
        and run.parent_run_id == root.id
        and run.owner_id == root.owner_id
        and run.parameters["episode"] == root.parameters["episode"]
    ):
        raise ValueError("Episode editor binding changed")
    return run


def children(session, root):
    if (
        root.executor_type != NAME
        or root.task.intent != NAME
        or root.task.metadata_json.get("episode_root_id") != root.id
        or root.parameters.get("episode_root_id") != root.id
        or len(root.metadata_json["productions"]) > 15
    ):
        raise ValueError("Invalid documentary root")
    for identity in root.metadata_json["productions"]:
        run = root_run(session, identity)
        if (
            run.owner_id != root.owner_id
            or run.task_id == root.task_id
            or run.task.metadata_json.get("episode_id") != root.id
        ):
            raise ValueError("A chapter no longer belongs to this production")
        yield run


def plan_part(cfg, part, index):
    short = part["vertical"]
    title = part["title"].strip() or cfg.channel
    shots = []
    beats = part["beats"]
    presenter = cfg.portrait and not short
    reserved = {0, len(beats) // 2, len(beats) - 1} if presenter else set()
    occupied = set(part.get("archive_scenes", []))
    # Never commission a background image for an already covered scene.
    # A title/diagram can occupy the spare seconds around a short video.
    panels = set()
    if not presenter and part.get("archive_first"):
        for i, b in enumerate(beats):
            if (
                i not in occupied
                and i > 0
                and i - 1 not in panels
                and b.get("phrases")
                and b.get("treatment") in ("contrast", "sequence", "emphasis")
            ):
                panels.add(i)
    moving = (
        moving_indices(
            beats, short, reserved | occupied | panels, fill_gaps=part.get("fill_motion_gaps", False)
        )
        if cfg.motion and len(beats) >= 4
        else set()
    )
    for i, beat in enumerate(beats):
        label = beat["label"]
        photo = part.get("archive_photos", {}).get(i)
        brief = beat["shot"]
        if cfg.public_topic and cfg.public_topic.casefold() not in brief.casefold():
            brief = f"Documentary reconstruction of {cfg.public_topic}. {brief}"
        graphic = i in reserved or (not presenter and (i in occupied or i in panels) and not photo)
        kind = "graphics" if graphic else "library" if photo else "image"
        if i in moving and kind != "graphics":
            kind = "video"
        # Measured speech sets final length. A low floor avoids silent holds on fast lines.
        frames = max(30, round(len(beat["line"].split()) * 8))
        style = ("push_in", "pan_left", "pull_out", "rise", "push_in", "pan_right")[i % 6]
        shots.append(
            Shot(
                purpose=title,
                duration_frames=frames,
                narration=beat["line"],
                visual_kind=kind,
                source_artifact_id=photo,
                visual_brief=brief if kind != "graphics" else "",
                layout="statement" if kind == "graphics" else "full_bleed",
                title=(label or title) if kind == "graphics" else "",
                eyebrow=cfg.channel if kind == "graphics" else "",
                media_motion=style if kind == "image" else "hold",
                framing="Central subject for a vertical frame"
                if short
                else "Wide screen, layered foreground and depth",
            )
        )
    return Storyboard(
        title=title,
        concept=cfg.remit,
        hook=beats[0]["line"],
        audio="voice_music",
        music_brief=cfg.music,
        scenes=shots,
    )


def commission(session, root, part, index, cast):
    cfg = Episode.model_validate(root.parameters["episode"])
    short = part["vertical"]
    if cfg.motion:
        from app.video_models import profile_for

        profile = profile_for(session, None)
        if not supports_motion(profile, short):
            cfg = cfg.model_copy(update={"motion": False})
    from app.episode_review import approved, destination

    stock = approved(session, root, writer(session, root))
    occupied = [destination(r)[1] for r in stock if destination(r)[0] == index and r.get("options")]
    photos = {
        destination(r)[1]: r["artifact_id"]
        for r in stock
        if destination(r)[0] == index
        and r.get("options")
        and not r["frames"]
        and not cfg.portrait
        and r.get("inspection", {}).get("issue") != "group"
    }
    plan = plan_part(
        cfg,
        {
            **part,
            "archive_scenes": occupied,
            "archive_photos": photos,
            "archive_first": bool(stock),
            "fill_motion_gaps": root.parameters["episode"].get("archive", False) and not stock,
        },
        index,
    )
    identity = Identity(
        colors=["#ff583e", "#16171b", "#ffefcf"],
        typography="editorial",
        language="English",
        visual_direction=cfg.art,
        audio_direction=cfg.music,
    )
    options = StudioOptions(
        format="reel" if short else "film",
        aspect="portrait" if short else "landscape",
        duration_seconds=min(600, max(5, round(sum(len(s.narration.split()) for s in plan.scenes) / 2.25))),
        audio=plan.audio,
    )
    row = create_material(
        session,
        Create(
            client_request_id=uuid4(),
            title=f"{cfg.channel} · {index + 1:02} · {plan.title}",
            brief=cfg.remit,
            options=options,
        ),
    )
    rev = publish_revision(
        session,
        row,
        plan,
        client_request_id=uuid4(),
        request_sha256=digest(plan.model_dump(mode="json")),
        frozen={
            **context(session, row),
            "project_snapshot": {"name": cfg.channel, "identity": identity.model_dump()},
        },
    )
    run = create_production(
        session,
        row.id,
        Produce(
            client_request_id=uuid4(),
            revision_id=rev.id,
            timing_policy="speech",
            voice=Voice(engine="chatterbox", language="en", reference_artifact_id=cast),
            presenter=GeneratePresenter(image_artifact_id=cfg.portrait, placement="cutaways")
            if not short and cfg.portrait
            else None,
        ),
    )
    run.task.metadata_json = {**run.task.metadata_json, "episode_id": root.id}
    run.parameters = {**run.parameters, "episode_speaker": cfg.voice}
    root.metadata_json = {**root.metadata_json, "productions": [*root.metadata_json["productions"], run.id]}
    append_event(
        session, root.id, "episode.commissioned", {"index": index, "material_id": row.id, "vertical": short}
    )
    return run


def exported(session, production, runs):
    export = registered_export_run(production, runs)
    if not export or export.status != "succeeded":
        error = next((r.error_message for r in runs if r.error_message), None)
        raise ValueError("Chapter export did not finish. " + (error or "Inspect Studio history.")[:400])
    item = session.scalars(
        select(Artifact).where(Artifact.run_id == export.id, Artifact.mime_type == "video/mp4")
    ).one()
    if (
        item.owner_id != production.owner_id
        or item.metadata_json.get("request_sha256") != export.parameters["native_request_sha256"]
    ):
        raise ValueError("Invalid chapter output")
    return {**source_snapshot(session, item.id, complete=True), "frames": item.metadata_json["frames"]}


class EpisodeProducer:
    name = NAME

    def execute(self, session, run):
        from app.assistant_controller import wait_for

        claim = run.worker_id, run.claimed_at
        last = 0

        def check(force=False):
            nonlocal last
            if not force and time.monotonic() - last < 1:
                return
            last = time.monotonic()
            session.refresh(run)
            if (run.worker_id, run.claimed_at) != claim or run.status in TERMINAL:
                raise RunStopped()
            if run.status == "cancel_requested" or run.task.metadata_json.get("stop_requested_at"):
                transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
                session.commit()
                raise RunStopped()

        try:
            for perm in PERMS:
                require(run.effective_permissions, perm)
            lock_task(session, run.task)
            check()
            transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
            transition(session, run, RunStatus.RUNNING, event_type="executor.started")
            author = writer(session, run)
            if author.status != "succeeded":
                raise ValueError(author.error_message or "Editorial pass stopped")
            from app.episode_film_check import schedule as check_motion
            from app.episode_review import schedule

            review = schedule(session, run, author) or check_motion(session, run, author)
            if review:
                wait_for(session, run, [review])
                session.commit()
                return "done"
            meta = author.metadata_json
            parts = meta["parts"]
            productions = list(children(session, run))
            clips = run.metadata_json["clips"]
            if len(productions) > len(clips):
                active = productions[-1]
                runs = all_runs(session, active)
                pending = [r for r in runs if r.status not in TERMINAL]
                if pending:
                    wait_for(session, run, pending)
                    session.commit()
                    return "done"
                clips = [*clips, exported(session, active, runs)]
                run.metadata_json = {**run.metadata_json, "clips": clips}
            if len(clips) < len(parts):
                cast = (
                    run.metadata_json.get("cast")
                    or packaged_sample(session, run, "en", run.parameters["episode"]["voice"]).id
                )
                run.metadata_json = {**run.metadata_json, "cast": cast, "title": meta["pitch"]["title"]}
                child = commission(session, run, parts[len(clips)], len(clips), cast)
                wait_for(session, run, [child])
                session.commit()
            else:
                ids = []
                for primary, clip in zip(productions, clips, strict=True):
                    runs = all_runs(session, primary)
                    if exported(session, primary, runs) != clip:
                        raise ValueError("A recorded export changed")
                    ids.extend(r.id for r in runs if r.status == "succeeded")
                screening = schedule(session, run, author, screening=True)
                if screening:
                    wait_for(session, run, [screening])
                    session.commit()
                    return "done"
                run.metadata_json = {**run.metadata_json, "studio_enqueue_only": False}
                session.commit()
                assemble(session, run, author, clips, ids, check)
        except RunStopped:
            session.rollback()
        except (ValueError, OSError, HTTPException) as exc:
            session.rollback()
            try:
                check(True)
                mark_failed(session, run, "EpisodeProductionFailed", str(exc)[:800])
                session.commit()
            except RunStopped:
                pass
        return "done"


def summary(session, run):
    editor = writer(session, run)
    meta = run.metadata_json
    thumbnail = session.get(Run, meta["thumbnail_run"]) if meta.get("thumbnail_run") else None
    phase = editor.metadata_json.get("stage", editor.status)
    if editor.status == "succeeded":
        phase = "assembling" if len(meta["clips"]) == len(editor.metadata_json["parts"]) else "producing"
    review = session.get(Run, meta["archive_review"]) if meta.get("archive_review") else None
    if review and review.status not in TERMINAL:
        phase = "inspecting"
    lead = editor.metadata_json.get("lead") or {}
    signal = next((x for x in editor.metadata_json.get("signals", []) if x["id"] == lead.get("signal")), None)
    pieces = []
    for index, part in enumerate(editor.metadata_json.get("parts", [])):
        pieces.append(
            {
                "title": part["title"],
                "vertical": part["vertical"],
                "words": sum(len(beat["line"].split()) for beat in part["beats"]),
                "seconds": meta["clips"][index]["frames"] / 30 if index < len(meta["clips"]) else None,
            }
        )
    return {
        "id": run.id,
        "task_id": run.task_id,
        "settings": {"archive": False, **run.parameters["episode"]},
        "archive_found": len(editor.metadata_json.get("archive", [])),
        "archive_reused": editor.metadata_json.get("archive_reused", 0),
        "archive_used": meta.get("archive_used"),
        "archive_seconds": meta.get("archive_seconds"),
        "archive_checked": len(review.metadata_json.get("verdicts", {})) if review else 0,
        "schedule": run.task.metadata_json.get("episode_schedule", {}),
        "title": meta.get("title") or (editor.metadata_json.get("pitch") or {}).get("title"),
        "status": run.status,
        "stage": phase,
        "signal": signal,
        "parts": pieces,
        "sources": [
            {k: p[k] for k in ("id", "url", "title", "publisher")}
            for p in editor.metadata_json.get("pages", [])
        ],
        "written": len(pieces),
        "done": len(meta["clips"]),
        "outputs": meta.get("outputs", []),
        "thumbnail": meta.get("thumbnail"),
        "thumbnail_pending": bool(thumbnail and thumbnail.status not in TERMINAL),
        "error": run.error_message,
        "created_at": run.created_at,
    }


@router.get("")
def episodes(session: DB):
    return [
        summary(session, r)
        for r in session.scalars(
            select(Run)
            .join(Task, Run.task_id == Task.id)
            .where(Run.executor_type == NAME)
            .order_by(
                Task.metadata_json["episode_schedule"]["next"].as_string().is_not(None).desc(),
                Run.created_at.desc(),
            )
            .limit(12)
        )
    ]


@router.post("", status_code=202)
def pilot(body: Episode, session: DB):
    run = start(session, body)
    session.commit()
    return summary(session, run)


@router.post("/{identity}/thumbnail", status_code=202)
def thumbnail(identity: UUID, session: DB):
    from app.episode_cover import enqueue

    episode = session.get(Run, str(identity))
    if not episode or episode.executor_type != NAME:
        raise HTTPException(404, "Unknown episode")
    if episode.status != "succeeded":
        raise HTTPException(409, "Finish the episode first")
    job = enqueue(session, episode)
    session.commit()
    return {"id": job.id}


@router.post("/{identity}/stop")
def stop(identity: UUID, session: DB):
    root = session.get(Run, str(identity))
    if not root or root.executor_type != NAME:
        raise HTTPException(404, "Unknown episode")
    result = cancel_task(session, root.task)
    session.commit()
    return result


@router.get("/{identity}/subtitles/{cut}")
def subtitles(identity: UUID, cut: int, session: DB):
    """Derive a download from immutable per-shot clocks, without a second transcription."""
    from fastapi import Response

    from app.studio_caption_track import cues, sidecar

    root = session.get(Run, str(identity))
    if (
        not root
        or root.executor_type != NAME
        or root.status != "succeeded"
        or cut < 0
        or cut >= len(root.metadata_json["outputs"]) - 1
    ):
        raise HTTPException(404, "Unknown cut")
    item = session.get(Artifact, root.metadata_json["outputs"][cut])
    if not item or item.purged_at or item.trashed_at:
        raise HTTPException(404, "Unavailable cut")
    parts = writer(session, root).metadata_json["parts"]
    clock = 0
    windows = []
    vertical = 0
    for part, production in zip(parts, children(session, root), strict=True):
        if part["vertical"]:
            vertical += 1
        if cut != vertical:
            continue
        render = session.get(Run, production.metadata_json["render_run_id"])
        if not (
            render
            and render.executor_type == "motion_render"
            and render.status == "succeeded"
            and render.owner_id == root.owner_id
            and render.task.metadata_json.get("studio_production_root_id") == production.id
        ):
            raise HTTPException(409, "Cannot confirm shot timing")
        for beat, shot in zip(part["beats"], render.parameters["composition"]["scenes"], strict=True):
            left = round(clock * 1000 / 30)
            clock += shot["duration_frames"]
            windows.append((left, round(clock * 1000 / 30), beat["line"]))
    if not windows or clock != item.metadata_json["frames"]:
        raise HTTPException(409, "The recorded shot clock does not match the delivered film")
    return Response(
        sidecar(cues(windows, [w[2] for w in windows])),
        media_type="application/x-subrip",
        headers={
            "Content-Disposition": f'attachment; filename="cut-{cut}.en.srt"',
            "Cache-Control": "private, no-store",
        },
    )
