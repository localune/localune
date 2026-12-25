"""Rebind previously inspected public sources from this owner's Library, never user uploads."""

from collections import defaultdict

from sqlalchemy import select

from app.models import Artifact, Run
from app.studio_materials import source_snapshot


def identity(row):
    # A new edit can move a shot. The source, rights, digest and normalization cannot change.
    return {
        k: v
        for k, v in row.items()
        if k not in {"options", "scene", "part", "prior_editor", "artifact_id", "inspection"}
    }


def matches_source(candidate, record):
    return (
        record.get("source_url") in candidate.urls
        and record.get("page") == candidate.page
        and record.get("title") == candidate.title
        and record.get("provider") == candidate.provider
        and record.get("creator") == candidate.creator
        and record.get("rights") == candidate.rights
        and bool(record.get("frames")) == candidate.video
    )


def available(session, editor, items):
    """Reuse only when the public catalog still offers that item under the same credit."""
    found = defaultdict(list)
    by_page = {item.page: item for item in items}
    seen = set()
    recent = (
        select(Artifact)
        .join(Run, Run.id == Artifact.run_id)
        .where(
            Run.owner_id == editor.owner_id,
            Artifact.owner_id == editor.owner_id,
            Run.executor_type == "episode_editor",
            Run.status == "succeeded",
            Artifact.trashed_at.is_(None),
            Artifact.purge_run_id.is_(None),
            Artifact.purged_at.is_(None),
        )
        .order_by(Artifact.created_at.desc())
        .limit(600)
    )
    for artifact in session.scalars(recent):
        entry = artifact.metadata_json.get("archive")
        if not isinstance(entry, dict) or not entry.get("options"):
            continue
        item = by_page.get(entry.get("page"))
        if not item or not matches_source(item, entry) or artifact.sha256 in seen:
            continue
        if found[item.page] and not item.video:
            continue
        try:
            source_snapshot(session, artifact.id, complete=True)
        except (ValueError, OSError):
            continue
        found[item.page].append({**entry, "prior_editor": artifact.run_id, "artifact_id": artifact.id})
        seen.add(artifact.sha256)
    return dict(found)


def check_origin(session, artifact, editor, record):
    prior = session.get(Run, record["prior_editor"])
    source = artifact.metadata_json.get("archive")
    return bool(
        prior
        and prior.id == artifact.run_id
        and prior.id != editor.id
        and prior.owner_id == editor.owner_id == artifact.owner_id
        and prior.executor_type == "episode_editor"
        and prior.status == "succeeded"
        and isinstance(source, dict)
        and identity(record) == identity(source)
    )


def previous_reporting(session, editor, topic):
    """Reuse only public article fields from a recent completed episode with the same explicit topic."""
    from datetime import timedelta

    from app.db import utcnow
    from app.episode_research import domain, english_prose, timed_program

    if not topic:
        return []
    previous = (
        select(Run)
        .where(
            Run.owner_id == editor.owner_id,
            Run.executor_type == "episode_editor",
            Run.status == "succeeded",
            Run.created_at >= utcnow() - timedelta(days=1),
            Run.parameters["episode"]["public_topic"].as_string() == topic,
        )
        .order_by(Run.created_at.desc())
        .limit(5)
    )
    for old in session.scalars(previous):
        parent = session.get(Run, old.parent_run_id) if old.parent_run_id else None
        if not (
            parent
            and parent.owner_id == editor.owner_id
            and parent.status == "succeeded"
            and parent.task_id == old.task_id
            and parent.metadata_json.get("editor") == old.id
            and parent.executor_type == "studio_episode"
            and parent.parameters["episode"].get("public_topic") == topic
        ):
            continue
        result = []
        for page in old.metadata_json.get("pages", [])[:12]:
            if (
                page.get("previously_retrieved")
                or domain(page["url"]) != page["publisher"]
                or not english_prose(page["text"])
                or timed_program(page["text"])
            ):
                continue
            result.append(
                {k: page[k] for k in ("title", "publisher", "text", "url")}
                | {"previously_retrieved": old.created_at.isoformat()}
            )
        return result
    return []
