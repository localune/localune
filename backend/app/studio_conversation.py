"""Bounded, local-only source materials from verified same-conversation films.

This is descriptive context, never model-selected row/Run/path authority.
The revision execution path must opt in before exposing this catalog.
"""

from copy import deepcopy

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Run
from app.studio_materials import digest, get_material, get_revision

MAX_MATERIALS = 6
MAX_WRAPPERS = 24


def require_revision_grant(capabilities):
    if capabilities is not None and not {"studio", "artifacts"}.issubset(capabilities):
        raise ValueError("Revising an earlier Studio material requires the Studio and Artifacts grants")


def require_library_sources(session, owner_id, ids):
    from app.mcp_operations import library_artifacts_by_id

    if not ids.issubset(library_artifacts_by_id(session, owner_id, ids)):
        raise ValueError("The source Studio material or its media is unavailable in the Library")


def check_revision_library(session, owner_id, export_id, revision, render):
    ids = {
        export_id,
        *revision.sources,
        *(binding["artifact_id"] for binding in render.parameters["bindings"]),
    }
    if soundtrack := render.parameters.get("soundtrack_artifact_id"):
        ids.add(soundtrack)
    # Private presenter segments aren't Library inputs. The existing reuse
    # contract verifies their role, originating registry and exact snapshots.
    require_library_sources(session, owner_id, ids)


def prior_visuals(session, revision, render):
    """Actual completed story sources, not the edited MP4 used as new B-roll."""
    from app.studio_materials import source_snapshot
    from app.studio_schema import Storyboard
    from app.studio_storyboard import visual_origin

    plan = Storyboard.model_validate(revision.storyboard)
    selected = {item["scene"]: item["artifact_id"] for item in render.parameters["bindings"]}
    result = []
    for index in range(len(plan.scenes)):
        origin = visual_origin(plan, index)
        shot = plan.scenes[origin]
        identity = selected.get(origin) or (
            str(shot.source_artifact_id) if shot.visual_kind == "library" else None
        )
        if identity:
            source = source_snapshot(session, identity, complete=True)
            if source != render.parameters["sources"].get(identity):
                raise ValueError("The original visual source changed")
            result.append({"scene": index, "artifact_id": identity, "source": source})
    return result


def revision_fingerprint(revision):
    return digest(
        {
            "storyboard": revision.storyboard,
            "options": revision.options,
            "project_snapshot": revision.project_snapshot,
            "brief": revision.brief,
            "sources": revision.sources,
        }
    )


def material_catalog(session, *, owner_id, conversation_id, location, capabilities=None):
    if location != "local":
        return {}
    try:
        require_revision_grant(capabilities)
    except ValueError:
        return {}
    from app.studio_assistant import final_output

    candidates = session.scalars(
        select(Run)
        .where(
            Run.owner_id == owner_id,
            Run.conversation_id == conversation_id,
            Run.executor_type == "assistant_studio",
            (Run.status == "succeeded")
            | (
                (Run.status == "canceled")
                & (
                    (Run.metadata_json["studio_assistant_children"][1]["kind"].as_string() == "production")
                    | (Run.metadata_json["studio_assistant_children"][2]["kind"].as_string() == "production")
                )
            ),
        )
        .order_by(Run.created_at.desc(), Run.id.desc())
        .limit(MAX_WRAPPERS)
    )
    result = {}
    for wrapper in candidates:
        try:
            output = final_output(session, wrapper, clean=True)
            if output is None:
                continue
            render = session.get(Run, output.run_id)
            material = get_material(session, render.parameters["studio_material_id"], active=True)
            if material.owner_id != owner_id:
                continue
            alias = "material:" + material.id
            if alias in result:
                continue
            revision = get_revision(session, material, render.parameters["studio_revision_id"])
            if revision is None:
                continue
            if capabilities is not None:
                check_revision_library(session, owner_id, output.id, revision, render)
            result[alias] = {
                "wrapper_id": wrapper.id,
                "material_id": material.id,
                "material_version": material.version,
                "revision_id": revision.id,
                "revision_sha256": digest(revision.storyboard),
                "context_sha256": revision_fingerprint(revision),
                "export_artifact_id": output.id,
                "export_sha256": output.sha256,
                "export_run_id": render.id,
                "public": {
                    "title": material.title,
                    "revision": revision.position,
                    "project": revision.project_snapshot.get("name"),
                    "options": deepcopy(revision.options),
                },
            }
        except (HTTPException, ValueError, KeyError, TypeError, OSError):
            # Unavailable old results remain historical data, not authority for
            # another task. A damaged old receipt cannot enable a target alias.
            continue
        if len(result) >= MAX_MATERIALS:
            break
    return result


def public_materials(catalog):
    return {alias: deepcopy(entry["public"]) for alias, entry in catalog.items()}


def current_materials(session, root):
    catalog = root.parameters.get("controller_studio_materials", {})
    capabilities = root.parameters.get("mcp_capabilities")
    if capabilities is None:
        return catalog
    eligible = {}
    for alias, captured in catalog.items():
        try:
            source_material(
                session,
                captured,
                owner_id=root.owner_id,
                conversation_id=root.conversation_id,
                capabilities=capabilities,
                lock=False,
            )
        except (HTTPException, ValueError, KeyError, TypeError, OSError):
            continue
        eligible[alias] = captured
    return eligible


def source_material(
    session, captured, *, owner_id, conversation_id, capabilities=None, check_version=True, lock=True
):
    """Revalidate the frozen parent before any revision-side queue publication."""
    from app.studio_assistant import final_output

    require_revision_grant(capabilities)
    wrapper = session.get(Run, captured["wrapper_id"])
    if not (
        wrapper
        and wrapper.owner_id == owner_id
        and wrapper.conversation_id == conversation_id
        and wrapper.executor_type == "assistant_studio"
        and wrapper.status in {"succeeded", "canceled"}
    ):
        raise ValueError("Choose a completed Studio material from this conversation")
    material = get_material(session, captured["material_id"], lock=lock, active=True)
    if material.owner_id != owner_id:
        raise ValueError("The source material owner changed")
    if check_version and material.version != captured["material_version"]:
        raise ValueError("The source material changed. Reload before revising it")
    revision = get_revision(session, material, captured["revision_id"])
    if (
        revision is None
        or digest(revision.storyboard) != captured["revision_sha256"]
        or revision_fingerprint(revision) != captured["context_sha256"]
    ):
        raise ValueError("The source storyboard changed")
    output = final_output(session, wrapper, clean=True)
    if not (
        output
        and output.id == captured["export_artifact_id"]
        and output.sha256 == captured["export_sha256"]
        and output.run_id == captured["export_run_id"]
    ):
        raise ValueError("The completed source film changed or is unavailable")
    render = session.get(Run, output.run_id)
    if (
        render.parameters.get("studio_material_id") != material.id
        or render.parameters.get("studio_revision_id") != revision.id
    ):
        raise ValueError("The source film no longer matches its saved storyboard")
    if capabilities is not None:
        check_revision_library(session, owner_id, output.id, revision, render)
    return material, revision, render
