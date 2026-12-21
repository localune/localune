"""Versioned Library annotations and reversible trash without breaking lineage."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select, true
from sqlalchemy.orm import Session

from app.db import session_scope, utcnow
from app.events import append_event
from app.models import Artifact, Run
from app.serialize import artifact_dict

router = APIRouter(prefix="/api/artifacts")
DB = Annotated[Session, Depends(session_scope, scope="function")]
DERIVED_LIMIT = 50


def _artifacts_in_order(session: Session, ids: list[str]) -> list[Artifact]:
    ordered = [item for item in dict.fromkeys(ids) if item]
    if not ordered:
        return []
    rows = {row.id: row for row in session.scalars(select(Artifact).where(Artifact.id.in_(ordered)))}
    return [rows[item] for item in ordered if item in rows]


def derived_artifact_ids(session: Session, artifact_id: str, limit: int = DERIVED_LIMIT) -> list[str]:
    parents = func.json_each(Artifact.parent_artifact_ids).table_valued("value")
    # Keep the Artifact mapper in the statement so owner restrictions apply
    # before ordering/limiting. Raw text would bypass the scoped ORM policy.
    rows = session.scalars(
        select(Artifact.id, Artifact.created_at)
        .join(parents, true())
        .where(parents.c.value == artifact_id, Artifact.id != artifact_id)
        .distinct()
        .order_by(Artifact.created_at.desc(), Artifact.id)
        .limit(limit)
    )
    return list(rows)


def lineage_dict(session: Session, artifact: Artifact) -> dict:
    sources = _artifacts_in_order(
        session, [item for item in artifact.parent_artifact_ids if item != artifact.id]
    )
    derived = _artifacts_in_order(session, derived_artifact_ids(session, artifact.id))
    return {
        "id": artifact.id,
        "sources": [artifact_dict(row) for row in sources],
        "derived": [artifact_dict(row) for row in derived],
    }


@router.get("")
def artifacts(
    session: DB,
    run_id: UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    kind: str = Query("", max_length=40, pattern=r"^[a-z_]*$"),
    search: str = Query("", max_length=200),
    view: Literal["active", "trash", "working", "final"] = "active",
    include_internal: bool = False,
):
    statement = select(Artifact)
    if run_id:
        root = session.get(Run, str(run_id))
        if root is not None and root.executor_type == "image_edit":
            from app.image_edits import accepted_artifacts

            try:
                accepted = accepted_artifacts(session, root, available=False)
            except ValueError as exc:
                raise HTTPException(409, "The accepted edit needs inspection") from exc
            statement = statement.where(Artifact.id.in_([row.id for row in accepted]))
        else:
            statement = statement.where(Artifact.run_id == str(run_id))
    else:
        statement = statement.where(
            Artifact.trashed_at.is_not(None) if view == "trash" else Artifact.trashed_at.is_(None)
        )
        statement = statement.where(Artifact.purged_at.is_(None))
        role = func.coalesce(Artifact.metadata_json["library_role"].as_string(), "standard")
        if view == "active":
            statement = statement.where(role != "working")
        elif view != "trash":
            statement = statement.where(role == view)
    if not run_id and not include_internal:
        statement = statement.where(Artifact.metadata_json["internal_media"].as_boolean().is_not(True))
        statement = statement.where(Artifact.metadata_json["internal_data_output"].as_boolean().is_not(True))
    if kind == "media":
        statement = statement.where(Artifact.artifact_type.in_(["image", "audio", "video"]))
    elif kind == "files":
        statement = statement.where(Artifact.artifact_type.not_in(["image", "audio", "video"]))
    elif kind == "references":
        statement = statement.where(
            Artifact.mime_type.in_(["application/pdf", "text/plain", "text/markdown"])
        )
    elif kind:
        statement = statement.where(Artifact.artifact_type == kind)
    if search.strip():
        term = search.strip()
        statement = statement.where(
            or_(
                *(
                    column.icontains(term, autoescape=True)
                    for column in (Artifact.title, Artifact.original_filename, Artifact.notes)
                )
            )
        )
    statement = statement.order_by(Artifact.created_at.desc(), Artifact.id).offset(offset).limit(limit)
    return [artifact_dict(row) for row in session.scalars(statement)]


@router.get("/{artifact_id}/lineage")
def lineage(artifact_id: UUID, session: DB):
    row = session.get(Artifact, str(artifact_id))
    if row is None:
        raise HTTPException(404, "Artifact not found")
    return lineage_dict(session, row)


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_updated_at: datetime | None


class EditArtifact(Version):
    title: str = Field(max_length=200)
    notes: str = Field(default="", max_length=4000)

    library_role: Literal["working", "final", "standard"] | None = None


def organize_production(session: Session, output: Artifact):
    """Only group products of a verified Studio tool call. Never follow input links."""
    from app.studio_assistant import child_tasks, recorded_final_output, stage_runs

    if output.artifact_type != "video" or not output.run_id:
        return
    wrapper = session.scalar(
        select(Run).where(
            Run.owner_id == output.owner_id,
            Run.executor_type == "assistant_studio",
            Run.status == "succeeded",
            Run.metadata_json["controller_tool_result"]["artifact_id"].as_string() == output.id,
        )
    )
    if wrapper is None:
        return
    try:
        if recorded_final_output(session, wrapper) is not output:
            raise ValueError("Unverified Studio export")
        generated = [
            run.id
            for kind, primary in child_tasks(session, wrapper)
            for run in stage_runs(session, kind, primary)
            if run.status == "succeeded"
        ]
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(409, "Studio history changed. No files have been moved.") from exc
    rows = session.scalars(
        select(Artifact)
        .where(
            Artifact.owner_id == output.owner_id,
            Artifact.run_id.in_(generated),
            Artifact.id != output.id,
            Artifact.library_updated_at.is_(None),
            Artifact.trashed_at.is_(None),
            Artifact.purge_run_id.is_(None),
            Artifact.purged_at.is_(None),
        )
        .order_by(Artifact.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    for item in rows:
        meta = item.metadata_json
        if (
            item.notes
            or meta.get("library_role")
            or meta.get("internal_media")
            or meta.get("internal_data_output")
        ):
            continue
        item.metadata_json = {**meta, "library_role": "working"}
        item.library_updated_at = utcnow()
        append_event(
            session,
            item.run_id,
            "artifact.library_updated",
            {"artifact_id": item.id, "final_artifact_id": output.id},
        )


def mutate(session, artifact_id, expected, values, event, *, library_role=None):
    from app.data_access import private_for_update

    row = private_for_update(session, Artifact, str(artifact_id))
    if row is None:
        raise HTTPException(404, "Artifact not found")
    if row.purged_at or row.purge_run_id:
        raise HTTPException(409, "This artifact is permanently deleted or deletion has already started")
    if row.library_updated_at != expected:
        raise HTTPException(409, "This artifact changed. Reload it before saving.")
    if library_role is not None:
        meta = dict(row.metadata_json)
        if library_role == "final" and meta.get("library_role") != "final":
            if row.trashed_at:
                raise HTTPException(409, "Restore this artifact before marking it final")
            organize_production(session, row)
        if library_role == "standard":
            meta.pop("library_role", None)
        else:
            meta["library_role"] = library_role
        row.metadata_json = meta
    for key, value in values.items():
        setattr(row, key, value)
    row.library_updated_at = utcnow()
    if row.run_id:
        append_event(session, row.run_id, event, {"artifact_id": row.id})
    session.commit()
    session.refresh(row)
    return artifact_dict(row)


@router.patch("/{artifact_id}")
def edit(artifact_id: UUID, body: EditArtifact, session: DB):
    return mutate(
        session,
        artifact_id,
        body.expected_updated_at,
        {"title": body.title.strip(), "notes": body.notes.strip()},
        "artifact.library_updated",
        library_role=body.library_role,
    )


@router.delete("/{artifact_id}")
def trash(artifact_id: UUID, body: Version, session: DB):
    return mutate(
        session, artifact_id, body.expected_updated_at, {"trashed_at": utcnow()}, "artifact.trashed"
    )


@router.post("/{artifact_id}/restore")
def restore(artifact_id: UUID, body: Version, session: DB):
    return mutate(session, artifact_id, body.expected_updated_at, {"trashed_at": None}, "artifact.restored")
