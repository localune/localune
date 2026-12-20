"""Typed image intent, bounded uploads, and artifact delivery."""

import io
import secrets
import tempfile
import warnings
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.artifacts import register_file
from app.config import get_settings
from app.db import session_scope
from app.image_models import resolve_request
from app.image_models import router as image_model_router
from app.image_schema import ImageRequest
from app.models import Artifact, Run
from app.paths import PathBoundaryError, safe_join
from app.permissions import permissions_for
from app.runner_client import RunnerClient, RunnerError, RunnerUnavailable
from app.runs import create_run, create_task, run_dict
from app.serialize import artifact_dict

router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(session_scope, scope="function")]
MAX_UPLOAD = 20 * 1024 * 1024
MAX_PIXELS = 64 * 1024 * 1024
FORMATS = {"PNG": (".png", "image/png"), "JPEG": (".jpg", "image/jpeg"), "WEBP": (".webp", "image/webp")}


@router.get("/images/capabilities")
def image_capabilities(session: DB, model_id: UUID | None = None, check_edit: bool = False):
    report = engine_capabilities(session, model_id)
    if not check_edit:
        return report
    from app.vision import vision_candidates

    candidates, _ = vision_candidates(session)
    return {**report, "edit_vision_available": bool(candidates)}


def engine_capabilities(session, model_id):
    if model_id:
        from app.image_models import frozen_model

        _, model = frozen_model(session, str(model_id), "t2i")
        if model and model.get("binding"):
            from app.image_setup_client import ImageSetupClient

            try:
                report = ImageSetupClient().runtime_setup_catalog()
                return {
                    "available": bool((report.get("managed_images") or {}).get("available")),
                    "backends": ["qwen"],
                    "configuration_source": "managed",
                }
            except (RunnerError, RunnerUnavailable):
                return {"available": False, "notice": "Connect the Host Runner to inspect this image engine"}
    try:
        return RunnerClient().request("GET", "/v1/photo/capabilities")
    except (RunnerError, RunnerUnavailable):
        return {
            "available": False,
            "status": "unknown",
            "notice": "Connect the Host Runner to inspect local image generation",
        }


@router.get("/images/runs/{run_id}/workflow")
def image_workflow(run_id: UUID, session: DB):
    from app.media_workflow import workflow_steps

    result = workflow_steps(session, run_id, {"photo_pipe", "wan_video", "wan_svi_video", "image_edit"})
    root = session.get(Run, str(run_id))
    if root.executor_type == "image_edit" and len(result["steps"]) == 1 and root.status == "succeeded":
        from app.image_edits import child

        accepted = child(session, root, root.metadata_json["accepted_run_id"])
        if accepted.executor_type != "photo_pipe" or accepted.status != "succeeded":
            raise HTTPException(409, "The accepted edit needs inspection")
        result["steps"].append(run_dict(accepted))
    return result


class ImageRetry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    translation: Literal["reuse", "retry", "original"] = "reuse"
    client_request_id: UUID | None = None


@router.post("/images/runs/{run_id}/retry", status_code=202)
def retry_image(run_id: UUID, session: DB, body: ImageRetry | None = None):
    body = body or ImageRetry()
    original = session.get(Run, str(run_id))
    if original is None:
        raise HTTPException(404, "Run not found")
    if original.executor_type == "image_edit":
        from app.image_edits import retry_edit

        retry = retry_edit(session, original, body)
        session.commit()
        return run_dict(retry)
    if original.executor_type != "photo_pipe" or original.status not in {"failed", "canceled", "interrupted"}:
        raise HTTPException(409, "Only finished unsuccessful image runs can be retried")
    identity = {"id": str(body.client_request_id), "translation": body.translation}

    def existing_retry():
        from app.media_retry_intent import existing_fresh, locked_source

        locked_source(session, original)
        if fresh := existing_fresh(session, original, identity, replayable=bool(body.client_request_id)):
            return fresh
        child = session.scalar(
            select(Run).where(Run.parent_run_id == original.id, Run.executor_type == "photo_pipe")
        )
        if child is not None:
            if body.client_request_id and child.metadata_json.get("image_retry_request") == identity:
                return child
            raise HTTPException(409, "This run already has a retry; inspect that run instead")
        return None

    if existing := existing_retry():
        return run_dict(existing)
    receipt = original.metadata_json.get("prompt_translation")
    if body.translation != "reuse" and not receipt:
        raise HTTPException(409, "This image has no translation to resolve")
    if receipt and body.translation == "reuse" and receipt.get("status") not in {"ready", "original"}:
        raise HTTPException(409, "Translation did not complete. Choose Retry translation or Use original")
    if receipt and body.translation == "reuse":
        from app.media_translation import validate_media_translation

        try:
            validate_media_translation(session, original)
        except (ValueError, OSError) as exc:
            raise HTTPException(
                409, "The saved translation receipt is unavailable. Choose Retry translation or Use original"
            ) from exc
    session.commit()
    try:
        info = RunnerClient().inspect_process(original.id)
        if info.get("alive") or info.get("completion_pending"):
            raise HTTPException(409, "The original process is still running")
    except RunnerUnavailable as exc:
        raise HTTPException(409, "Runner must be reachable before retrying") from exc
    except RunnerError as exc:
        if exc.status_code != 404:
            raise HTTPException(409, "Cannot confirm original process has stopped") from exc
    session.refresh(original)
    if existing := existing_retry():
        return run_dict(existing)
    for relative in original.parameters.get("inputs", []):
        if not safe_join(get_settings().data_dir, relative).is_file():
            raise HTTPException(422, "A source image is missing")
    from app.media_retry_intent import finish_retry, task_for_retry

    task = task_for_retry(session, original, body.translation)
    retry = create_run(
        session,
        task,
        run_type="image",
        capability=original.capability,
        executor_type="photo_pipe",
        execution_target=original.execution_target,
        parameters={
            **{
                key: value
                for key, value in original.parameters.items()
                if key != "managed_image_native_deadline_at"
            },
            **(receipt["original"] if receipt and body.translation != "reuse" else {}),
        },
        requested_gpu=original.requested_gpu,
        requested_resources=original.requested_resources,
        permissions=original.effective_permissions,
        retry_class="safe",
        parent_run_id=original.id if task.id == original.task_id else None,
        metadata={
            "image_retry_request": identity,
            **(
                {"image_model_selection": original.metadata_json["image_model_selection"]}
                if original.metadata_json.get("image_model_selection")
                else {}
            ),
            **({"prompt_translation": receipt} if receipt and body.translation == "reuse" else {}),
        },
    )
    if receipt and body.translation == "retry":
        from app.media_translation import enqueue_translation, recovery_options

        enqueue_translation(session, retry, recovery_options(receipt, "retry"), policy=receipt["policy"])
    elif receipt and body.translation == "original":
        from app.media_translation import recovery_options

        original_receipt = {
            key: value
            for key, value in receipt.items()
            if key not in {"artifact_id", "artifact_sha256", "reused_from_run_id"}
        }
        retry.parameters = {
            **retry.parameters,
            "translation": {**recovery_options(receipt, "original"), "review": False},
        }
        retry.metadata_json = {
            **retry.metadata_json,
            "prompt_translation": {
                **original_receipt,
                "status": "original",
                "effective": receipt["original"],
                "bypass_of": original.id,
            },
        }
        from app.events import append_event

        append_event(
            session, retry.id, "media.translation.bypassed", {"original_run_id": original.id, "by": "user"}
        )
    finish_retry(session, original, retry, identity)
    session.commit()
    return run_dict(retry)


def get_artifact(session: Session, artifact_id: UUID) -> Artifact:
    artifact = session.get(Artifact, str(artifact_id))
    if artifact is None:
        raise HTTPException(404, "Artifact not found")
    return artifact


@router.post("/images/runs", status_code=202)
def enqueue_image(body: ImageRequest, session: DB):
    if body.video_prompt:
        from app.video import capabilities

        if not capabilities()["available"]:
            raise HTTPException(409, "Local video needs setup before queuing an animated result")
    run = create_image_run(session, body)
    session.commit()
    return run_dict(run)


def fresh_seed(session, parents, *, previous=None):
    excluded = {42}  # Legacy external pipeline/sd-cli default.
    for parent in parents:
        source = session.get(Run, parent.run_id) if parent.run_id else None
        values = [parent.metadata_json.get("seed")]
        if source:
            values.append(source.parameters.get("seed"))
            # Older managed Runs froze their actual seed in the native
            # command receipt rather than top-level parameters.
            runtime = source.parameters.get("managed_image_runtime") or {}
            values.append((runtime.get("command") or {}).get("seed"))
        excluded.update(value for value in values if type(value) is int)
    seed = secrets.randbits(32) if previous is None else (previous + 1) % (2**32)
    while seed in excluded or seed == previous:
        seed = (seed + 1) % (2**32)
    return seed


def create_image_run(session, body: ImageRequest, *, task=None, parent_run_id=None):
    if body.verify_changes:
        from app.image_edits import enqueue_edit

        return enqueue_edit(session, body, task=task, parent_run_id=parent_run_id)
    body, model_snapshot = resolve_request(session, body)
    parents = [get_artifact(session, item) for item in body.input_artifact_ids]
    for parent in parents:
        if parent.purged_at or parent.purge_run_id:
            raise HTTPException(409, "A source image was deleted or is being permanently deleted")
        if parent.artifact_type != "image":
            raise HTTPException(422, "Source artifacts must be images")
        try:
            source = safe_join(get_settings().data_dir, parent.relative_path)
        except PathBoundaryError as exc:
            raise HTTPException(422, "Source image is outside artifact storage") from exc
        if not source.is_file():
            raise HTTPException(422, "Source image is missing from storage")
    if body.mode == "upscale":
        width = parents[0].metadata_json.get("width", 0)
        height = parents[0].metadata_json.get("height", 0)
        if not width or not height or width * height * 16 > MAX_PIXELS:
            raise HTTPException(422, "Upscale output must be at most 64 megapixels; use a smaller source")
    capability = {
        "t2i": "image.generate",
        "img2img": "image.edit",
        "recompose": "image.recompose",
        "upscale": "image.upscale",
    }[body.mode]
    prompt = body.edit_prompt if body.mode == "img2img" else body.prompt
    task = task or create_task(
        session, title=prompt[:80] or "Upscale image", prompt=prompt, capability=capability, intent="image"
    )
    parameters = body.model_dump(mode="json", exclude={"input_artifact_ids", "gpu"})
    parameters.update(
        inputs=[parent.relative_path for parent in parents],
        parent_artifact_ids=[parent.id for parent in parents],
        repeats=1,
    )
    if body.backend in {"qwen", "krea2"} and body.mode != "upscale" and body.seed is None:
        # Replaying a reference's initial noise can reconstruct an oversharpened
        # near-copy in Qwen 2.1. Freeze a fresh seed once, never on each dispatch.
        parameters["seed"] = fresh_seed(session, parents)
    resources = {"gpu": body.gpu}
    if model_snapshot:
        parameters["image_model"] = model_snapshot
        if model_snapshot.get("binding"):
            resources.update(
                gpu_count=model_snapshot["binding"]["gpu_count"], ram_mib=model_snapshot["binding"]["ram_mib"]
            )
    if body.backend == "krea2":
        parameters["krea_inputs"] = [
            {"relative_path": parent.relative_path, "size_bytes": parent.size_bytes, "sha256": parent.sha256}
            for parent in parents
        ]
        if body.mode == "img2img":
            width, height = parents[0].metadata_json.get("width"), parents[0].metadata_json.get("height")
            if not width or not height:
                raise HTTPException(422, "Krea Edit requires verified source dimensions")
            # max_side is an upper bound. Editing a small source must not
            # silently enlarge it; callers can still request explicit dimensions.
            scale = min(1.0, min(body.max_side or 1024, 2048) / max(width, height))
            parameters["width"] = body.width or max(256, round(width * scale / 32) * 32)
            parameters["height"] = body.height or max(256, round(height * scale / 32) * 32)
        if parameters["width"] * parameters["height"] > 2_097_152:
            raise HTTPException(422, "Krea output must be at most two megapixels")
        # Host loading/mmap bookkeeping still needs RAM even with all inference
        # weights on CUDA. Admission covers the measured loader RSS plus headroom;
        # it never authorizes model offload or CPU execution.
        resources.update(
            gpu_count=model_snapshot["gpu_count"],
            ram_mib=max(12288, model_snapshot["model_file"]["size"] // (1024 * 1024) + 4096),
        )
    from app.vision_inputs import pin_media_inputs

    pin_media_inputs(session, parent_run_id, parameters)
    run = create_run(
        session,
        task,
        run_type="image",
        capability=capability,
        executor_type="photo_pipe",
        execution_target="container" if model_snapshot and model_snapshot.get("binding") else "host",
        parameters=parameters,
        requested_gpu=body.gpu,
        requested_resources=resources,
        permissions=permissions_for("image_generation"),
        retry_class="safe",
        parent_run_id=parent_run_id,
        metadata={"image_model_selection": body._selection} if body._selection else None,
    )
    if body._selection:
        from app.events import append_event

        append_event(session, run.id, "image.model.selected", body._selection)
    from app.media_translation import enqueue_translation

    enqueue_translation(session, run, body.translation)
    return run


# Uses the same registry/Settings rows as Models; selection creates no workload.
router.include_router(image_model_router)


@router.post("/images/uploads", status_code=201)
def upload_image(session: DB, file: Annotated[UploadFile, File()]):
    artifact = save_image_upload(session, file.filename, file.file.read(MAX_UPLOAD + 1))
    session.commit()
    return artifact_dict(artifact)


def save_image_upload(session, filename, data, *, pending_files=None):
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Images must be at most 20 MiB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in FORMATS or image.width * image.height > MAX_PIXELS:
                    raise HTTPException(422, "Use PNG, JPEG, or WebP up to 64 megapixels")
                suffix, mime = FORMATS[image.format]
                metadata = {"width": image.width, "height": image.height, "source": "upload"}
                image.verify()
            # Some formats only check headers in verify(); decode before writing
            # any artifact so truncated payloads produce validation errors.
            with Image.open(io.BytesIO(data)) as image:
                image.load()
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise HTTPException(422, "Invalid or oversized image") from exc
    with tempfile.NamedTemporaryFile(suffix=suffix) as temporary:
        temporary.write(data)
        temporary.flush()
        artifact = register_file(
            session,
            source=Path(temporary.name),
            artifact_type="image",
            mime_type=mime,
            original_filename=Path(filename or "image").name[:300],
            run_id=None,
            metadata=metadata,
            pending_files=pending_files,
        )
    return artifact


@router.get("/artifacts/{artifact_id}")
def artifact_detail(artifact_id: UUID, session: DB):
    return artifact_dict(get_artifact(session, artifact_id))


def artifact_response(artifact: Artifact, *, thumbnail=False):
    if artifact.purged_at:
        raise HTTPException(410, "This artifact was permanently deleted; its history is preserved")
    if artifact.purge_run_id:
        raise HTTPException(409, "Permanent deletion of this artifact is in progress")
    if artifact.metadata_json.get("internal_data_output"):
        raise HTTPException(409, "This raw Python output is internal; use the verified analysis export")
    relative = artifact.thumbnail_relative_path if thumbnail else artifact.relative_path
    try:
        path = safe_join(get_settings().data_dir, relative)
    except PathBoundaryError as exc:
        raise HTTPException(404, "Artifact file is unavailable") from exc
    if not path.is_file():
        raise HTTPException(404, "Artifact file is unavailable")
    is_image = artifact.artifact_type == "image" and artifact.mime_type in {
        item[1] for item in FORMATS.values()
    }
    return FileResponse(
        path,
        media_type="image/jpeg" if thumbnail else artifact.mime_type,
        filename=artifact.original_filename or path.name,
        content_disposition_type="inline"
        if is_image
        or (artifact.mime_type == "text/vtt" and artifact.metadata_json.get("subtitle_language"))
        or (artifact.artifact_type == "audio" and artifact.mime_type == "audio/wav")
        or (artifact.artifact_type == "video" and artifact.mime_type == "video/mp4")
        else "attachment",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.get("/artifacts/{artifact_id}/file")
def artifact_file(artifact_id: UUID, session: DB):
    response = artifact_response(get_artifact(session, artifact_id))
    session.rollback()  # File delivery may outlive a short SQLite transaction.
    return response


@router.get("/artifacts/{artifact_id}/thumbnail")
def artifact_thumbnail(artifact_id: UUID, session: DB):
    response = artifact_response(get_artifact(session, artifact_id), thumbnail=True)
    session.rollback()
    return response
