"""Durable infer → act → observe conversation orchestration, with no occupied waiting slot."""

import asyncio
import hashlib
import json
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select

from app.assistant_action_contracts import readable_artifact
from app.assistant_controller_tools import (
    TOOLS,
    available_tools,
    catalog,
    observation,
    public_catalog,
    scope_source_observation,
    subtree,
    withdrawn_observations,
    wrapper_parameters,
)
from app.assistant_decisions import Decision
from app.assistant_video_profiles import public_catalog as public_video_catalog
from app.chat_providers import chat_permissions, snapshot_provider
from app.db import utcnow
from app.dependencies import depend_on
from app.events import append_event
from app.image_control_contract import MODEL_FIT_POLICY
from app.mcp_turn_policy import (
    CONTROLLER_REFERENCE_CHARS,
    REPLY_SOURCE_UNAVAILABLE,
    controller_reply_sources_visible,
    eligible_artifact_refs,
    merged_reply_sources,
    scoped_prerequisite_decision_context,
)
from app.models import Artifact, Conversation, Message, Run
from app.runs import create_run, create_task, mark_failed, transition
from app.state import TERMINAL, RunStatus
from app.studio_assistant_contract import stopped_studio_outcomes
from app.task_control import lock_task

VERSION = "react-v1"
PROTOCOL = "llamaindex-react-v1"
VERIFIED_EDITS = True
MAX_STEPS = 16


def missing_outcomes(observations, outcomes):
    counts = {}
    studio_counts = {}
    soundtracks = {}
    media = {
        "image.generate": "image",
        "image.edit": "image",
        "image.recompose": "image",
        "image.upscale": "image",
        "video.generate": "video",
        "avatar.animate": "avatar",
        "podcast.adapt": "podcast",
        "avatar.adapt": "avatar_adaptation",
        "audio.speech": "audio",
        "audio.music": "audio",
        "audio.effects": "audio",
    }
    for item in observations:
        if item.get("status") != "succeeded":
            continue
        name = item["tool"]
        if name == "studio.produce" and "video" in item.get("produced_types", []):
            index = item.get("studio_outcome_index")
            if isinstance(index, int) and not isinstance(index, bool):
                studio_counts[index] = studio_counts.get(index, 0) + 1
        kind = media.get(name)
        types = item.get("produced_types", [])
        expected_type = {"avatar": "video", "avatar_adaptation": "video", "podcast": "audio"}.get(kind, kind)
        if kind and expected_type in types:
            counts[kind] = counts.get(kind, 0) + 1
        if name == "audio.effects" and "audio" in types and "video" in types:
            soundtracks["effects"] = soundtracks.get("effects", 0) + 1
        if name == "audio.mix_score" and "video" in types:
            soundtracks["music"] = soundtracks.get("music", 0) + 1
        if name == "agent.create" and item.get("agent_ids"):
            counts["agent_draft"] = counts.get("agent_draft", 0) + len(item["agent_ids"])
        if name == "chat.reply":
            counts["text"] = counts.get("text", 0) + 1
        if name in {"data.create", "data.analyze"} and any(
            kind not in {"log", "git_diff", "code_patch"} for kind in types
        ):
            counts["files"] = counts.get("files", 0) + 1
        if name in {"project.create", "project.create_code"}:
            counts["project"] = counts.get("project", 0) + 1
        if name in {"project.create_code", "coding.local"} and any(
            kind in {"code_patch", "git_diff"} for kind in types
        ):
            counts["local_changes"] = counts.get("local_changes", 0) + 1
        if name == "system.inspect" and "json" in types:
            counts["system_state"] = counts.get("system_state", 0) + 1
    # Talking avatars are videos, but one output cannot fulfill two separate
    # deliverables. Reserve explicitly requested avatars before allocating the
    # remaining avatar videos to ordinary video outcomes, regardless of order.
    avatars = counts.get("avatar", 0)
    reserved = min(avatars, sum(item["count"] for item in outcomes if item["kind"] == "avatar"))
    counts["avatar"] = reserved
    counts["video"] = counts.get("video", 0) + avatars - reserved
    pending = []
    for index, item in enumerate(outcomes):
        if item["kind"] == "studio_material":
            completed = min(item["count"], studio_counts.get(index, 0))
            if completed < item["count"]:
                pending.append({**item, "remaining": item["count"] - completed, "outcome_index": index})
            continue
        soundtrack = item.get("soundtrack") if item["kind"] == "audio" else None
        available = soundtracks if soundtrack else counts
        key = soundtrack or item["kind"]
        completed = min(item["count"], available.get(key, 0))
        available[key] = available.get(key, 0) - completed
        if completed < item["count"]:
            pending.append({**item, "remaining": item["count"] - completed})
    return pending


def automatic(body):
    return body.action == "auto" and not any(
        getattr(body, name, None)
        for name in (
            "commit",
            "publish",
            "load",
            "stop",
            "continuation",
            "new_project",
            "analysis_agent_source_run_id",
        )
    )


def enqueue(session, conversation, body, *, commit=True, external=None):
    from app.chat_attachments import link_attachments, message_content, save_attachments

    snapshot = snapshot_provider(session, conversation)
    external_capabilities = external.capabilities if external is not None else None
    if (
        external is not None
        and snapshot["location"] != "local"
        and (external.local_only or "external_ai" not in external.capabilities)
    ):
        raise HTTPException(403, "This integration requires a configured local provider")
    from app.assistant_image_profiles import inventory

    image_catalog = (
        inventory(session, body.content) if external is None or "images" in external.capabilities else {}
    )
    from app.assistant_video_profiles import inventory as video_inventory

    video_catalog, video_reference, video_ambiguous = {}, None, False
    if external is None or "video" in external.capabilities:
        selected = body.media.model_id if body.media else None
        video_catalog, video_reference, video_ambiguous = video_inventory(
            session, selected, prompt=body.content
        )
    user = Message(
        conversation_id=conversation.id,
        role="user",
        content=message_content(body.content, body.attachments),
        metadata_json={
            "user_text": body.content,
            "execution_mode": "assistant",
            "execution_mode_override": body.execution_mode,
        },
    )
    session.add(user)
    session.flush()
    if body.attachments:
        user.metadata_json = {
            **user.metadata_json,
            "attachments": save_attachments(session, user, body.attachments),
        }
    if body.reasoning is not None:
        from app.chat_reasoning import certificate, validated_options

        options = validated_options(session, conversation.model, body.reasoning, conversation.max_tokens)
        user.metadata_json = {
            **user.metadata_json,
            "reasoning": options,
            "reasoning_certificate": certificate(session, conversation.model),
        }
    ids = [str(aid) for aid in body.image_artifact_ids] + (
        [str(body.audio_artifact_id)] if body.audio_artifact_id else []
    )
    if body.source_podcast_id:
        if (
            external is not None
            or body.source_video_id
            or not body.audio_artifact_id
            or body.audio_artifact_id == body.source_podcast_id
        ):
            raise HTTPException(422, "Choose one podcast source and a separate voice sample in Chat")
        ids.append(str(body.source_podcast_id))
    if body.source_video_id:
        ids.append(str(body.source_video_id))
    ids += [item["id"] for item in user.metadata_json.get("attachments", [])]
    if body.data:
        ids += [str(aid) for aid in body.data.input_artifact_ids]
    if body.effects and body.effects.video_artifact_id:
        ids.append(str(body.effects.video_artifact_id))
    if external is not None:
        ids.extend(external.input_ids)
    counts, inputs, library_attachments = {}, [], []
    for aid in dict.fromkeys(ids):
        artifact = session.get(Artifact, aid)
        if artifact is None or artifact.owner_id != conversation.owner_id or artifact.trashed_at is not None:
            raise HTTPException(422, "Choose your existing untrashed input artifacts")
        if aid in {str(value) for value in body.image_artifact_ids} and artifact.artifact_type != "image":
            raise HTTPException(422, "Choose image artifacts as image references")
        if aid == str(body.audio_artifact_id) and artifact.artifact_type != "audio":
            raise HTTPException(422, "Choose an audio artifact as the recording")
        if aid == str(body.source_video_id) and artifact.artifact_type != "video":
            raise HTTPException(422, "Choose a video artifact as the source")
        if aid == str(body.source_podcast_id) and artifact.artifact_type not in {"audio", "video"}:
            raise HTTPException(422, "Choose an audio or video podcast")
        if aid in {str(body.source_video_id), str(body.source_podcast_id)} or (
            external is not None and aid in external.input_ids and artifact.artifact_type != "image"
        ):
            library_attachments.append(
                {
                    "id": artifact.id,
                    "name": artifact.original_filename,
                    "kind": "library",
                    "size_bytes": artifact.size_bytes,
                    "sha256": artifact.sha256,
                }
            )
        counts[artifact.artifact_type] = counts.get(artifact.artifact_type, 0) + 1
        inputs.append(
            {
                "alias": f"input:{artifact.artifact_type}:{counts[artifact.artifact_type]}",
                "origin": "current_attachment",
                "source_message_id": user.id,
                "snapshot": {
                    "id": artifact.id,
                    "sha256": artifact.sha256,
                    "relative_path": artifact.relative_path,
                    "size_bytes": artifact.size_bytes,
                },
            }
        )
    recent = session.scalar(
        select(Run)
        .where(
            Run.conversation_id == conversation.id,
            Run.executor_type == "assistant_controller",
            Run.status.in_(TERMINAL),
        )
        .order_by(Run.created_at.desc(), Run.id.desc())
        .limit(1)
    )
    confirmed_search = (
        recent is not None
        and external is None
        and body.web_search.enabled
        and bool(body.web_search.query)
        and body.web_search.query == body.content
        and recent.metadata_json.get("proposed_web_query") == body.content
        and not body.attachments
        and snapshot["location"] == "local"
    )
    recent_work = None
    # A clarification before any tool call is ordinary dialogue. Keep its
    # visible turns in prior_context without marking an empty workflow active.
    if (
        recent is not None
        and recent.metadata_json.get("lookup_needs_detail")
        and recent.metadata_json.get("controller_outcome") == "clarify"
        and not recent.metadata_json.get("controller_steps")
    ):
        recent = None
    if recent is not None:
        from app.creation_context import eligible

        previous_request = recent.parameters.get("controller_request")
        recent_user_id = (
            previous_request.get("user_message_id") if isinstance(previous_request, dict) else None
        )
        recent_user = (
            session.get(Message, recent_user_id) if external is not None and recent_user_id else None
        )
        if external is None or (
            recent_user is not None
            and recent_user.role == "user"
            and recent_user.conversation_id == conversation.id
            and recent_user.run_id == recent.id
            and eligible(recent_user)
        ):
            recent_work = {"instruction": recent.parameters["content"][:4000], "steps": []}
        prior_counts, previous_sources = {}, []
        for step in recent.metadata_json.get("controller_steps", []):
            observed = step.get("observation")
            if observed is None:
                continue
            if recent_work is not None:
                recent_work["steps"].append(
                    {
                        "tool": step["tool"],
                        "status": observed["status"],
                        # Historical audio summaries have no independent receipt.
                        "summaries": []
                        if external is not None and step["tool"] == "audio.analyze"
                        else observed["summaries"][:2],
                        "agent_ids": observed["agent_ids"],
                    }
                )
            previous_sources.extend(
                {
                    **item,
                    "origin": "previous_result",
                    "source_tool": step["tool"],
                    "source_step": step["index"],
                }
                for item in step.get("artifacts", [])
            )
        previous_sources.extend(
            {
                **item,
                "origin": "previous_attachment"
                if item.get("origin") in {None, "current_attachment"}
                else item["origin"],
            }
            for item in recent.parameters.get("controller_inputs", [])
        )
        seen = {item["snapshot"]["id"] for item in inputs}
        for item in eligible_artifact_refs(
            session, conversation.owner_id, external_capabilities, previous_sources
        ):
            if len(inputs) >= 32:
                break
            row = session.get(Artifact, item["snapshot"]["id"])
            if (
                row is None
                or row.id in seen
                or row.owner_id != conversation.owner_id
                or row.trashed_at is not None
                or any(
                    getattr(row, key) != item["snapshot"].get(key)
                    for key in ("relative_path", "size_bytes", "sha256")
                )
                or (snapshot["location"] != "local" and row.artifact_type not in {"image", "audio", "video"})
            ):
                continue
            seen.add(row.id)
            prior_counts[row.artifact_type] = prior_counts.get(row.artifact_type, 0) + 1
            inputs.append(
                {
                    "alias": f"previous:{row.artifact_type}:{prior_counts[row.artifact_type]}",
                    "snapshot": item["snapshot"],
                    **{
                        key: item[key]
                        for key in ("origin", "source_tool", "source_step", "source_message_id")
                        if key in item
                    },
                }
            )
    from app.conversation_assets import prior_context

    prior = prior_context(
        session,
        conversation,
        user,
        excluded={item["snapshot"]["id"] for item in inputs},
        limit=max(0, 32 - len(inputs)),
        capabilities=external_capabilities,
    )
    history_sources = {"inherited_reply_sources": prior["reply_sources"]} if prior["reply_sources"] else {}
    prior_counts = {}
    for item in inputs:
        if item["alias"].startswith("previous:"):
            kind = session.get(Artifact, item["snapshot"]["id"]).artifact_type
            prior_counts[kind] = max(prior_counts.get(kind, 0), int(item["alias"].rsplit(":", 1)[1]))
        if "source_message_id" not in item and item["snapshot"]["id"] in prior["sources"]:
            item["source_message_id"] = prior["sources"][item["snapshot"]["id"]]
    for item in eligible_artifact_refs(
        session, conversation.owner_id, external_capabilities, prior["inputs"]
    ):
        artifact = session.get(Artifact, item["snapshot"]["id"])
        if snapshot["location"] != "local" and artifact.artifact_type not in {"image", "audio", "video"}:
            continue
        prior_counts[artifact.artifact_type] = prior_counts.get(artifact.artifact_type, 0) + 1
        inputs.append(
            {**item, "alias": f"previous:{artifact.artifact_type}:{prior_counts[artifact.artifact_type]}"}
        )
    user.metadata_json = {
        **user.metadata_json,
        "images": [
            {
                "id": item["snapshot"]["id"],
                "name": session.get(Artifact, item["snapshot"]["id"]).original_filename,
            }
            for item in inputs
            if item["origin"] == "current_attachment" and item["alias"].startswith("input:image:")
        ],
        **({"mcp_integration_id": external.integration_id} if external is not None else {}),
    }
    from app.studio_assistant_contract import project_catalog
    from app.studio_conversation import material_catalog

    creative_catalog, studio_catalog = {}, {}
    if external is None or "studio" in external.capabilities:
        creative_catalog = project_catalog(
            session, owner_id=conversation.owner_id, location=snapshot["location"]
        )
        studio_catalog = material_catalog(
            session,
            owner_id=conversation.owner_id,
            conversation_id=conversation.id,
            location=snapshot["location"],
            capabilities=external_capabilities,
        )
    task = create_task(
        session,
        title=body.content[:80],
        prompt=body.content,
        capability="assistant.orchestrate",
        intent="assistant",
        conversation_id=conversation.id,
    )
    request = body.model_dump(mode="json", exclude={"attachments"})
    run = create_run(
        session,
        task,
        run_type="orchestration",
        capability="assistant.orchestrate",
        executor_type="assistant_controller",
        execution_target="container",
        retry_class="safe",
        parameters={
            "controller_version": VERSION,
            "controller_protocol": PROTOCOL,
            "controller_image_policy": MODEL_FIT_POLICY,
            "controller_verified_edits": VERIFIED_EDITS,
            "controller_web_image_policy": "public-images-v1",
            "controller_studio_policy": "studio-v1",
            **(
                {"controller_reference_policy": "film-v1"}
                if external is None and (body.source_video_id or body.web_search.enabled)
                else {}
            ),
            **(
                {"controller_avatar_adaptation": True}
                if external is None
                and counts.get("image")
                and counts.get("audio")
                and (body.source_video_id or body.web_search.enabled)
                else {}
            ),
            **(
                {"controller_podcast_adaptation": True}
                if external is None
                and body.audio_artifact_id
                and (body.source_podcast_id or body.source_video_id or body.web_search.enabled)
                else {}
            ),
            "controller_studio_timing_policy": "fit",
            "controller_studio_revision_policy": "source-v1",
            "controller_studio_materials": studio_catalog,
            "controller_creative_projects": creative_catalog,
            "content": body.content,
            "controller_request": {**request, "user_message_id": user.id, "model": conversation.model},
            "controller_provider": snapshot,
            "controller_inputs": inputs,
            "planner_context": prior["history"],
            **(
                {"pending_lookup": prior["pending_lookup"]}
                if prior.get("pending_lookup")
                and snapshot["location"] == "local"
                and body.web_search.enabled
                and not body.web_search.query
                and external is None
                else {}
            ),
            **history_sources,
            "recent_work": recent_work,
            "controller_image_catalog": image_catalog,
            "controller_video_catalog": video_catalog,
            **({"controller_video_model_reference": video_reference} if video_reference else {}),
            **({"controller_video_model_ambiguous": True} if video_ambiguous else {}),
            "reference_text": user.content[len(body.content) :][:CONTROLLER_REFERENCE_CHARS],
            "web_search": body.web_search.model_dump(),
            **({"confirmed_search": True} if confirmed_search else {}),
            **({"mcp_capabilities": sorted(external.capabilities)} if external is not None else {}),
            **{name: request.get(name) for name in ("coding", "data", "effects")},
            "execution_deadline_at": (utcnow() + timedelta(hours=24)).isoformat(),
        },
        metadata={"controller_steps": [], "controller_phase": "decide"},
    )
    user.run_id = run.id
    from app.personal_memory import preferences, schedule_recall

    recall = schedule_recall(session, run, conversation, body.content)
    if (
        recall
        and external is None
        and body.web_search.enabled
        and not body.web_search.query
        and body.web_search.discovery != "local"
    ):
        run.parameters = {
            **run.parameters,
            "memory_lookup": "ask" if preferences(session)["confirm_web_search"] else "auto",
        }
    link_attachments(session, user, run)
    if library_attachments:
        # Existing Library files keep their producing Run when a turn references them.
        user.metadata_json = {
            **user.metadata_json,
            "attachments": [*user.metadata_json.get("attachments", []), *library_attachments],
        }
    session.add(
        Message(
            conversation_id=conversation.id,
            role="assistant",
            content="",
            run_id=run.id,
            metadata_json={
                "partial": True,
                "orchestration": True,
                "routing_only": False,
                "controller_version": VERSION,
                **history_sources,
            },
        )
    )
    conversation.updated_at = utcnow()
    if conversation.title == "New conversation":
        conversation.title = body.content[:80]
    if commit:
        session.commit()
    return run


def message_for(session, run):
    row = session.scalar(select(Message).where(Message.run_id == run.id, Message.role == "assistant"))
    if row is None:
        raise ValueError("Controller has no originating response")
    return row


def replace_failed_progress(session, root):
    """Replace only the last dispatch label. Never overwrite actual partial text."""
    steps = root.metadata_json.get("controller_steps", [])
    if not steps:
        return
    row = session.scalar(select(Message).where(Message.run_id == root.id, Message.role == "assistant"))
    if row is None or not row.metadata_json.get("partial") or row.content != steps[-1].get("reason"):
        return
    completed = sum((s.get("observation") or {}).get("status") == "succeeded" for s in steps)
    row.content = (
        f"The workflow stopped. Steps completed successfully: {completed}. "
        "Check the last error in the activity details before retrying. Completed results are preserved."
    )


def wait_for(session, root, runs):
    transition(
        session,
        root,
        RunStatus.WAITING_FOR_TOOL,
        event_type="assistant.awaiting_tool",
        payload={"run_ids": [row.id for row in runs]},
    )
    root.worker_id = None
    root.lease_expires_at = None
    for row in runs:
        depend_on(session, root, row, require_success=False)


def sources(session, root):
    import re

    from app.http_fetch import prompt_public_urls, public_url

    # Parse resource syntax only. Whether to read a supplied domain is a model
    # decision, never inferred here from imperative verbs or subject keywords.
    urls = prompt_public_urls(root.parameters["content"])
    for match in re.finditer(
        r"(?<![\w@./-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}(?::[0-9]{1,5})?(?:/[^\s<>\"']*)?",
        root.parameters["content"],
        re.I,
    ):
        url = public_url("https://" + match.group().rstrip(".,;!?)]}"))
        if url and url not in urls and len(urls) < 3:
            urls.append(url)

    links = {f"input:source:{index}": url for index, url in enumerate(urls, 1)}
    steps = root.metadata_json.get("controller_steps", [])
    withdrawn = withdrawn_observations(session, root, steps)
    for step in steps:
        if step["index"] in withdrawn:
            continue
        offset = 0
        for data in step.get("observation", {}).get("tool_data", []):
            for source in data.get("sources", []) if isinstance(data, dict) else []:
                offset += 1
                links[f"step:{step['index']}:source:{offset}"] = source["url"]
    return links


def analysis_catalog(session, root):
    """Read existing typed analysis provenance; never infer intent from wording."""
    capabilities = root.parameters.get("mcp_capabilities")
    if root.parameters["controller_provider"]["location"] != "local" or (
        capabilities is not None and "documents" not in capabilities
    ):
        return {}
    from app.data_agent_draft import capture

    rows = session.execute(
        select(Message, Run)
        .join(Run, Message.run_id == Run.id)
        .where(
            Message.conversation_id == root.conversation_id,
            Message.role == "user",
            Run.executor_type == "orchestrator",
            Run.status == "succeeded",
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(16)
    )
    entries = {}
    for user, source in rows:
        if not source.parameters.get("data") or source.owner_id != root.owner_id:
            continue
        try:
            snapshot = capture(session, root.conversation_id, user, source, controller=root)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        entries[f"analysis:{source.id}"] = snapshot
        if len(entries) >= 8:
            break
    return entries


def decision_reference_context(session, root):
    from app.conversation_assets import reference_context

    entries = catalog(session, root)
    return {
        "inputs_and_results": public_catalog(entries),
        "reference_context": reference_context(session, entries.values()),
    }


def decision_saved_sources(session, root, *, queued=None):
    from app.studio_conversation import current_materials, public_materials

    materials = (
        public_materials(current_materials(session, root))
        if queued is None or queued.get("studio_materials")
        else {}
    )
    analyses = (
        [
            {"alias": alias, "goal": source["definition"]["goal"], "input_names": source["input_names"]}
            for alias, source in analysis_catalog(session, root).items()
        ]
        if queued is None or queued.get("analysis_results")
        else []
    )
    if queued is None:
        return {"studio_materials": materials, "analysis_results": analyses}
    # Revalidate a queued decision without adding aliases it did not capture.
    return {
        "studio_materials": {
            alias: entry
            for alias, entry in queued.get("studio_materials", {}).items()
            if materials.get(alias) == entry
        },
        "analysis_results": [entry for entry in queued.get("analysis_results", []) if entry in analyses],
    }


def decision_context(session, root):
    from app.personal_memory import recalled

    observations = []
    steps = root.metadata_json.get("controller_steps", [])
    withdrawn = withdrawn_observations(session, root, steps)
    for step in steps:
        observed = step.get("observation")
        if observed:
            # The full tool record/artifacts stay in their own Runs. Model context
            # contains bounded untrusted observations, never filesystem locations.
            projected = {
                "index": step["index"],
                "tool": step["tool"],
                "arguments": step["arguments"],
                "status": observed["status"],
                "summaries": observed["summaries"],
                "responses": observed["responses"],
                "errors": observed["errors"],
                "agent_ids": observed["agent_ids"],
                "produced_types": observed["produced_types"],
                **(
                    {"studio_outcome_index": observed["studio_outcome_index"]}
                    if "studio_outcome_index" in observed
                    else {}
                ),
                **(
                    {"studio_attempt_exhausted": True}
                    if observed.get("studio_attempt_exhausted") is True
                    else {}
                ),
                **({"studio_stop": observed["studio_stop"]} if observed.get("studio_stop") else {}),
                "tool_data_excerpt": json.dumps(observed["tool_data"], ensure_ascii=False)[:6000],
            }
            observations.append(scope_source_observation(projected, step["index"], withdrawn))
    available = available_tools(root.parameters)
    schemas = {
        TOOLS[name].arguments.__name__: TOOLS[name].arguments.model_json_schema() for name in available
    }
    from app.studio_assistant_contract import public_projects

    context = {
        "saved_user_context": recalled(session, root),
        "creative_projects": public_projects(root.parameters.get("controller_creative_projects", {})),
        "instruction": root.parameters["content"],
        "current_time": utcnow().isoformat(),
        "recent_context": root.parameters.get("planner_context", []),
        **(
            {"pending_lookup": root.parameters["pending_lookup"]}
            if root.parameters.get("pending_lookup")
            else {}
        ),
        "recent_work": root.parameters.get("recent_work"),
        "selected_data": root.parameters.get("data"),
        "reference_text": root.parameters.get("reference_text", ""),
        "tools": available,
        "argument_types": schemas,
        **decision_saved_sources(session, root),
        **decision_reference_context(session, root),
        "image_models": {
            key: value
            for key, value in root.parameters.get("controller_image_catalog", {}).items()
            if key != "requested_render"
        },
        "video_models": public_video_catalog(root.parameters.get("controller_video_catalog", {})),
        "selected_video_settings": root.parameters.get("controller_request", {}).get("media"),
        "video_model_policy": "Honor the reviewed video model, format and duration. If no model is selected, prefer an offered original-image recurrent model for longer continuous reference-based films where consistency matters; its workload can take hours. Use the default or a short-preview model for quick previews or text-only video. Only registered aliases may be selected; actual native readiness is checked before dispatch. Ask for clarification when the requested result conflicts with reviewed settings.",
        "image_contract_version": root.parameters.get("controller_image_policy"),
        "verified_image_edit": root.parameters.get("controller_verified_edits", False),
        "image_model_policy": (
            "Honor a model explicitly requested by the user. For automatic image.edit, choose the installed model whose edit_capabilities fit the intended changes; the configured default is a preference, not proof of task fitness. Identify what would actually have to change in the supplied subject and what may carry over. Compare those changes with each compatible model's conditioning strengths and limitations. A request can preserve the subject, camera and framing while substantially changing its internal proportions. Use the user's words for the edit brief; do not promote incidental source properties or your own suggestions into requirements. Freeze the chosen model before execution; do not silently replace it during retries. Other image operations retain their configured default, and result-bound agent drafts retain their compatible source model."
            if root.parameters.get("controller_image_policy") == MODEL_FIT_POLICY
            else "Honor an explicit image_model; otherwise use the configured per-operation default. Reference images select content, not the generator. A recurring draft bound to a newly produced result retains its compatible result model."
            if root.parameters.get("controller_image_policy") == "configured-default-v2"
            else "Legacy scope: retain a compatible source profile or the frozen configured default unless explicitly overridden."
        ),
        "sources": sources(session, root),
        "selected_web_query": (root.parameters.get("web_search") or {}).get("query", ""),
        "observations": observations,
        "remaining_tool_budget": MAX_STEPS - len(observations),
        "outcomes": root.metadata_json.get("controller_outcomes", []),
        "missing_outcomes": missing_outcomes(observations, root.metadata_json.get("controller_outcomes", [])),
    }
    if root.parameters.get("mcp_capabilities") is not None:
        return scoped_prerequisite_decision_context(context)
    return context


def decision_run(session, root, *, replaces=None):
    from app.llama import prepare_consumer

    index = len(root.metadata_json.get("controller_steps", []))
    key = f"decision:{root.id}:{index}"
    if replaces is not None:
        key += f":refresh:{replaces}"
    snapshot = root.parameters["controller_provider"]
    child = create_run(
        session,
        root.task,
        run_type="planning",
        capability="assistant.decide",
        executor_type="assistant_decision",
        execution_target="container",
        operation_key=key,
        parameters={
            **snapshot,
            "model": root.parameters["controller_request"]["model"],
            "execution_deadline_at": root.parameters["execution_deadline_at"],
            "decision_context": decision_context(session, root),
            "controller_protocol": root.parameters.get("controller_protocol"),
        },
        permissions=chat_permissions(snapshot),
        retry_class="safe" if snapshot.get("location") == "local" else "inspect",
        parent_run_id=root.id,
    )
    prepare_consumer(session, child)
    root.metadata_json = {**root.metadata_json, "controller_phase": "decision", "decision_run_id": child.id}
    wait_for(session, root, [child])


def memory_query_guard(session, root, context, decision):
    """Check proposed queries before a web child can be queued, including ReAct fallback."""
    if (
        decision.tool not in {"web.search", "web.image_search"}
        or not root.parameters.get("memory_lookup")
        or not (context.get("saved_user_context") or {}).get("sources")
    ):
        return None
    import re

    from app.assistant_intents import lookup_history
    from app.personal_memory import recalled

    query = decision.arguments["query"]
    typed = " ".join([context["instruction"], *lookup_history(context)])
    if set(re.findall(r"\w+", query.casefold())) <= set(re.findall(r"\w+", typed.casefold())):
        return None
    if recalled(session, root) != context["saved_user_context"]:
        raise ValueError("Saved context changed before search. Please send your request again.")
    if root.parameters["memory_lookup"] == "ask":
        return query
    return None


def discovery_mode(root, tool):
    options = root.parameters.get("web_search") or {}
    if tool == "web.search" and options.get("enabled") and "mcp_capabilities" not in root.parameters:
        # A previous client with Web on can send a short search query,
        # but did not opt into opening result pages or loading previews.
        return options.get("discovery") or ("snippets" if root.metadata_json.get("single_lookup") else None)
    return None


def dispatch(session, root, decision, *, selected_passage=None):

    steps = list(root.metadata_json.get("controller_steps", []))
    index = len(steps) + 1
    name = decision.tool
    if name not in available_tools(root.parameters):
        raise ValueError("The proposed tool is unavailable in this request scope")
    args = TOOLS[name].arguments.model_validate(decision.arguments)
    if name in {"web.search", "web.image_search"}:
        selected_query = (root.parameters.get("web_search") or {}).get("query", "").strip()
        if selected_query and args.query != selected_query:
            raise ValueError(
                "Use the selected public search query exactly; do not send private instructions instead"
            )
    snapshot = root.parameters["controller_provider"]
    if name == "podcast.adapt":
        from app.podcast_adaptation import request_parameters

        params = request_parameters(session, root, decision.arguments)
        executor, permissions = "podcast_adaptation", list(TOOLS[name].permissions)
    elif name == "avatar.adapt":
        from app.avatar_adaptation import request_parameters

        params = request_parameters(session, root, decision.arguments)
        executor, permissions = "avatar_adaptation", list(TOOLS[name].permissions)
    elif name == "studio.produce":
        from app.studio_assistant import request_parameters

        params = request_parameters(session, root, decision.arguments)
        executor, permissions = "assistant_studio", list(TOOLS[name].permissions)
    elif name in {"web.search", "web.read", "web.image_search", "web.image_import", "artifact.read"}:
        params = {
            "tool": name,
            "arguments": args.model_dump(),
            "execution_deadline_at": root.parameters["execution_deadline_at"],
            "controller_parent_id": root.id,
        }
        if name in {"web.search", "web.image_search"} and root.parameters.get("memory_lookup"):
            decision_run = session.get(Run, root.metadata_json["decision_run_id"])
            saved = decision_run.parameters["decision_context"].get("saved_user_context")
            if saved and saved.get("sources"):
                params["memory_decision_id"] = decision_run.id
        if mode := discovery_mode(root, name):
            params["discovery"] = mode
        if name in {"web.read", "web.image_import"}:
            links = sources(session, root)
            if any(alias not in links for alias in args.sources):
                raise ValueError("Read only supplied source aliases")
            params["urls"] = [links[alias] for alias in args.sources]
        if name == "artifact.read":
            entries = catalog(session, root)
            if any(alias not in entries for alias in args.artifacts):
                raise ValueError("Read only supplied artifact aliases")
            params["inputs"] = [entries[alias] for alias in args.artifacts]
            executor, permissions = "assistant_artifact", ["filesystem_read"]
        else:
            executor, permissions = "assistant_web", list(TOOLS[name].permissions or ("network_read",))
    else:
        if name == "chat.reply" and selected_passage and root.metadata_json.get("single_lookup"):
            root.metadata_json = {**root.metadata_json, "selected_passage": selected_passage}
        params = wrapper_parameters(session, root, name, decision.arguments)
        deadline = datetime.fromisoformat(root.parameters["execution_deadline_at"])
        if name != "video.generate":
            deadline = min(deadline, utcnow() + timedelta(hours=4))
        params["execution_deadline_at"] = deadline.isoformat()
        executor = "assistant_tool_setup"
        permissions = chat_permissions(snapshot, list(TOOLS[name].permissions))
    child = create_run(
        session,
        root.task,
        run_type="tool",
        capability="assistant.tool",
        executor_type=executor,
        execution_target="container",
        operation_key=f"tool:{root.id}:{index}",
        parameters=params,
        permissions=permissions,
        retry_class="inspect",
        parent_run_id=root.id,
        metadata={"studio_enqueue_only": True} if name == "studio.produce" else None,
    )
    fingerprint = hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    step = {
        "index": index,
        "tool": name,
        "arguments": args.model_dump(),
        "reason": decision.reason,
        "run_id": child.id,
        "request_sha256": fingerprint,
    }
    steps.append(step)
    child.parameters = {**child.parameters, "controller_tool_context": {"root_id": root.id, "tool": name}}
    root.metadata_json = {**root.metadata_json, "controller_steps": steps, "controller_phase": "tool"}
    append_event(
        session,
        root.id,
        "assistant.tool.requested",
        {"index": index, "tool": name, "reason": decision.reason, "run_id": child.id},
    )
    message_for(session, root).content = decision.reason
    wait_for(session, root, [child])


def verify_wrapper(session, run, *, recheck_media=False):
    root_id = run.parameters.get("controller_parent_id")
    if root_id is None:
        return
    root = session.get(Run, root_id)
    if (
        root is None
        or root.executor_type != "assistant_controller"
        or root.parameters.get("controller_version") != VERSION
        or root.owner_id != run.owner_id
        or root.conversation_id != run.conversation_id
    ):
        raise ValueError("Invalid controller tool binding")
    anchor = session.get(Run, run.parent_run_id) if run.parent_run_id != root.id else run
    if (
        anchor is None
        or anchor.parent_run_id != root.id
        or anchor.task_id != root.task_id
        or anchor.owner_id != root.owner_id
        or (anchor.id != run.id and anchor.metadata_json.get("child_run_id") != run.id)
    ):
        raise ValueError("Controller tool provenance changed")
    step = next(
        (step for step in root.metadata_json.get("controller_steps", []) if step["run_id"] == anchor.id), None
    )
    if step is None:
        raise ValueError("Tool was not published by this controller")
    frozen_request = {
        key: value for key, value in anchor.parameters.items() if key != "controller_tool_context"
    }
    digest = hashlib.sha256(
        json.dumps(frozen_request, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    if digest != step.get("request_sha256"):
        raise ValueError("Controller tool request changed after publication")
    if run.executor_type in {"assistant_web", "assistant_artifact"}:
        if run.parameters.get("tool") != step["tool"] or run.parameters.get("arguments") != step["arguments"]:
            raise ValueError("Controller read arguments changed before execution")
        if source := run.parameters.get("memory_decision_id"):
            from app.personal_memory import recalled

            decision = session.get(Run, source)
            if (
                not decision
                or decision.parent_run_id != root.id
                or decision.owner_id != root.owner_id
                or recalled(session, root)
                != decision.parameters["decision_context"].get("saved_user_context")
            ):
                raise ValueError("Saved context changed before starting the search")
        if run.parameters.get("discovery") != discovery_mode(root, step["tool"]):
            raise ValueError("Controller search scope changed before execution")
        if step["tool"] in {"web.read", "web.image_import"}:
            links = sources(session, root)
            if run.parameters.get("urls") != [links.get(alias) for alias in step["arguments"]["sources"]]:
                raise ValueError("Controller public sources changed")
        if step["tool"] == "artifact.read":
            entries = catalog(session, root)
            inputs = [entries.get(alias) for alias in step["arguments"]["artifacts"]]
            if None in inputs or run.parameters.get("inputs") != inputs:
                raise ValueError("Controller artifacts changed")
    if run.executor_type == "assistant_tool_setup":
        conversation = session.get(Conversation, root.conversation_id)
        selected = snapshot_provider(session, conversation)
        frozen = root.parameters["controller_provider"]
        for field in ("provider", "provider_id", "location", "secret_ref", "provider_config_version"):
            if selected.get(field) != frozen.get(field):
                raise ValueError("The selected provider changed during the controller task")
        if not str(frozen["endpoint"]).startswith("llamacpp:") and selected["endpoint"] != frozen["endpoint"]:
            raise ValueError("The selected provider endpoint changed during the controller task")
        expected = wrapper_parameters(session, root, step["tool"], step["arguments"])
        for field in (
            "action",
            "content",
            "image_artifact_ids",
            "audio_artifact_id",
            "coding",
            "data",
            "media",
            "effects",
            "new_project",
            "load",
            "stop",
            "publish",
            "commit",
            "agent_draft_authorized",
            "web_search",
            "user_message_id",
            "speech_model_id",
            "avatar_model_id",
            "avatar_profile",
            "controller_reply_context",
            "controller_data_agent_source",
            "controller_agent_media_kind",
            "controller_agent_scope",
            "controller_image_request",
            "score_mix",
        ):
            if run.parameters.get(field) != expected.get(field):
                raise ValueError("Controller tool scope changed before execution")
    elif recheck_media:
        field = "media" if step["tool"] == "video.generate" else "controller_image_request"
        if field in anchor.parameters:
            expected = wrapper_parameters(session, root, step["tool"], step["arguments"])
            if anchor.parameters[field] != expected.get(field):
                raise ValueError("Controller media scope changed before publication")


def controller_results(session, root, *, all_artifacts=False):
    results, _ = project_controller_results(session, root, all_artifacts=all_artifacts)
    return results


def project_controller_results(session, root, *, all_artifacts=False):
    from app.assistant import task_results

    entries, artifacts, seen = [], [], set()
    completed_studio_steps = {}
    for step in root.metadata_json.get("controller_steps", []):
        rows = subtree(session, root, step["run_id"])
        anchor = rows[0]
        wrapper = next((row for row in rows if row.executor_type == "orchestrator"), None)
        source = (
            session.scalar(select(Message).where(Message.run_id == wrapper.id, Message.role == "assistant"))
            if wrapper
            else None
        )
        result = (
            task_results(session, source, wrapper, artifact_runs=rows if all_artifacts else None)
            if source
            else {}
        )
        if step["tool"] in {"web.image_import", "audio.mix_score"}:
            from app.serialize import artifact_dict

            if step["tool"] == "audio.mix_score":
                output_ids = [
                    row.id
                    for row in rows
                    if row.id == anchor.metadata_json.get("child_run_id")
                    and row.executor_type == "timeline_render"
                    and row.status == "succeeded"
                ]
                output_type = "video"
            else:
                output_ids, output_type = [anchor.id], "image"
            outputs = session.scalars(
                select(Artifact)
                .where(
                    Artifact.run_id.in_(output_ids),
                    Artifact.owner_id == root.owner_id,
                    Artifact.artifact_type == output_type,
                    Artifact.trashed_at.is_(None),
                    Artifact.purged_at.is_(None),
                    Artifact.purge_run_id.is_(None),
                )
                .order_by(Artifact.created_at, Artifact.id)
            )
            result = {"steps": [], "artifacts": [artifact_dict(item) for item in outputs]}
        if step["tool"] == "podcast.adapt":
            from app.podcast_adaptation import final_audio, progress
            from app.serialize import artifact_dict

            result = {
                "steps": [],
                "artifacts": [artifact_dict(item) for item in final_audio(session, anchor)],
            }
            if anchor.status not in TERMINAL:
                result["podcast_progress"] = progress(anchor)
        if step["tool"] == "avatar.adapt":
            from app.avatar_adaptation import final_videos
            from app.serialize import artifact_dict

            outputs = (
                session.scalars(
                    select(Artifact).where(
                        Artifact.run_id == anchor.metadata_json.get("final_run_id"),
                        Artifact.owner_id == root.owner_id,
                        Artifact.artifact_type == "video",
                    )
                )
                if anchor.metadata_json.get("final_run_id")
                else []
            )
            result = {"steps": [], "artifacts": [artifact_dict(item) for item in final_videos(rows, outputs)]}
        if step["tool"] == "studio.produce":
            from app.serialize import artifact_dict
            from app.studio_assistant import available_final_output, recorded_final_output

            if anchor.parent_run_id != root.id or anchor.task_id != root.task_id:
                raise ValueError("Studio observation requires its composed tool")
            recorded = (
                recorded_final_output(session, anchor) if anchor.status in {"succeeded", "canceled"} else None
            )
            output = available_final_output(session, recorded)
            revision_id = anchor.metadata_json.get("controller_tool_result", {}).get("revision_id")
            if recorded is not None and anchor.status == "canceled":
                revision_id = session.get(Run, recorded.run_id).parameters["studio_revision_id"]
                completed_studio_steps[step["index"]] = {
                    "outcome_index": anchor.parameters["outcome_index"],
                    "artifact_id": recorded.id,
                }
            result = {
                "steps": [],
                "artifacts": [artifact_dict(output)] if output is not None else [],
                "studio_material_id": anchor.metadata_json.get("studio_material_id"),
                "studio_revision_id": revision_id,
            }
        for artifact in result.get("artifacts", []):
            if artifact["id"] not in seen:
                artifacts.append(artifact)
                seen.add(artifact["id"])
        status = step.get("observation", {}).get("status") or (
            "running"
            if any(row.status not in TERMINAL for row in rows)
            else "failed"
            if any(row.status != "succeeded" for row in rows)
            else "succeeded"
        )
        if step["index"] in completed_studio_steps:
            status = "succeeded"
        data = anchor.metadata_json.get("controller_tool_result") or {}
        links = (
            data.get("sources", [])
            if step["tool"] in {"web.search", "web.image_search", "web.image_import"}
            else [
                {"url": page["url"], "title": page.get("title") or page["url"]}
                for page in data.get("pages", [])
            ]
        )
        # MCP and older callers expect the same URL/title pair in compact
        # and full results. Enrich only the interactive discovery surface.
        interactive_search = discovery_mode(root, step["tool"])
        cards = []
        for item in links[:6]:
            card = {"url": item["url"], "title": item.get("title") or item["url"]}
            if interactive_search:
                if item.get("engines"):
                    card["engines"] = item["engines"]
                if item.get("snippet"):
                    card["snippet"] = item["snippet"][:700]
                support = root.metadata_json.get("selected_passage")
                if support and support["url"] == item["url"]:
                    card["passage"] = support["quote"]
                if image := anchor.metadata_json.get("web_previews", {}).get(item["url"]):
                    card["preview"] = image
                if item.get("origin") in ("page", "snippet"):
                    card["origin"] = item["origin"]
            cards.append(card)
        entries.append(
            {
                "index": step["index"],
                "tool": step["tool"],
                "reason": step["reason"],
                "status": status,
                "run_id": anchor.id,
                "result": result,
                **(
                    {
                        "search": {
                            "query": step["arguments"]["query"],
                            "pages_read": data.get("pages_read", 0),
                            "unavailable": data.get("unavailable"),
                            "partial": bool(data.get("partial")),
                        }
                    }
                    if interactive_search
                    else {}
                ),
                "sources": cards,
                **(
                    {
                        "agent_draft": {
                            "agent_id": source.metadata_json["agent_id"],
                            "source_message_id": source.id,
                        }
                    }
                    if source and source.metadata_json.get("agent_id")
                    else {}
                ),
            }
        )
    return (
        {
            "controller_steps": entries,
            "steps": [],
            "artifacts": artifacts,
            "task_status": root.status,
            "controller_outcomes": root.metadata_json.get("controller_outcomes", []),
            "controller_root_id": root.id,
        },
        completed_studio_steps,
    )


class AssistantToolSetupExecutor:
    """Prepare each capability through its existing reviewed enqueue contract."""

    name = "assistant_tool_setup"

    def execute(self, session, run):
        from app.assistant import enqueue_assistant
        from app.chat import MessageBody
        from app.task_control import cancel_task

        verify_wrapper(session, run)
        root = session.get(Run, run.parameters["controller_parent_id"])
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        if not controller_reply_sources_visible(session, root):
            mark_failed(session, run, "ProviderError", REPLY_SOURCE_UNAVAILABLE)
            return "done"
        session.commit()
        params = dict(run.parameters)
        if "score_mix" in params:
            from app.effects_mix import publish_score
            from app.permissions import require
            from app.timelines import capabilities

            require(run.effective_permissions, "filesystem_read")
            require(run.effective_permissions, "workspace_write")
            profile = capabilities()
            lock_task(session, run.task)
            session.refresh(run)
            if run.status in TERMINAL:
                return "done"
            if run.task.metadata_json.get("stop_requested_at") or run.status == "cancel_requested":
                if run.status != "cancel_requested":
                    transition(session, run, RunStatus.CANCEL_REQUESTED, event_type="run.cancel_requested")
                transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
                return "done"
            verify_wrapper(session, run)
            child = publish_score(session, run, profile)
            run.metadata_json = {**run.metadata_json, "child_run_id": child.id}
            transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
            return "done"
        values = {key: value for key, value in params.items() if key in MessageBody.model_fields}
        body = MessageBody.model_validate(values)
        user = Message(
            conversation_id=run.conversation_id,
            role="user",
            content=body.content,
            metadata_json={
                "user_text": body.content,
                "execution_mode": "assistant",
                "controller_internal": True,
                "routing_only": True,
            },
        )
        session.add(user)
        session.flush()
        if params.get("controller_data_agent_source"):
            user.metadata_json = {
                **user.metadata_json,
                "data_agent_source": params["controller_data_agent_source"],
            }
        result = enqueue_assistant(
            session,
            session.get(Conversation, run.conversation_id),
            user,
            body,
            commit=False,
            parent_run_id=run.id,
        )
        child = session.get(Run, result["id"])
        child.parameters = {
            **child.parameters,
            "controller_parent_id": root.id,
            "execution_deadline_at": root.parameters["execution_deadline_at"],
            "verify_image_changes": root.parameters.get("controller_verified_edits", False),
            **{
                key: params[key]
                for key in ("controller_agent_scope", "controller_image_request")
                if key in params
            },
            **(
                {"controller_agent_media_kind": params["controller_agent_media_kind"]}
                if params.get("controller_agent_media_kind")
                else {}
            ),
            **(
                {"controller_project_name": params["controller_project_name"]}
                if params.get("controller_project_name")
                else {}
            ),
            **(
                {
                    "controller_reply_context": params["controller_reply_context"],
                    "user_message_id": root.parameters["controller_request"]["user_message_id"],
                }
                if "controller_reply_context" in params
                else {}
            ),
        }
        child.task.metadata_json = {
            **child.task.metadata_json,
            "controller_parent_id": root.id,
            "controller_anchor_id": run.id,
        }
        response = message_for(session, child)
        response.metadata_json = {**response.metadata_json, "controller_internal": True, "routing_only": True}
        run.metadata_json = {**run.metadata_json, "child_run_id": child.id}
        lock_task(session, root.task)
        session.refresh(run)
        if root.task.metadata_json.get("stop_requested_at") or run.status == "cancel_requested":
            cancel_task(session, child.task)
            if run.status != "cancel_requested":
                transition(session, run, RunStatus.CANCEL_REQUESTED, event_type="run.cancel_requested")
            transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
        else:
            transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
        return "done"


def finish_stopped_studio(session, run, steps, replied):
    observations = [step["observation"] for step in steps if step.get("observation")]
    stopped = stopped_studio_outcomes(observations)
    if not stopped:
        return False
    pending = missing_outcomes(observations, run.metadata_json["controller_outcomes"])
    if not pending or any(item.get("outcome_index") not in stopped for item in pending):
        return False
    stops = [stopped[item["outcome_index"]] for item in pending]
    interrupted = next((stop for stop in stops if stop["status"] == "interrupted"), None)
    message = message_for(session, run)
    if not replied:
        message.content = (
            "The Studio production was stopped. AI Station could not confirm cleanup."
            if interrupted
            else "The Studio production was canceled."
        )
    message.metadata_json = {**message.metadata_json, "partial": False, "routing_only": False}
    run.metadata_json = {
        **run.metadata_json,
        "controller_phase": "finished",
        "controller_outcome": "replied" if replied else "studio_stopped",
    }
    if interrupted:
        run.metadata_json = {**run.metadata_json, "controller_studio_stop_run_id": interrupted["run_id"]}
        run.error_type = "Interrupted"
        run.error_message = "AI Station could not confirm cleanup of the stopped Studio production."
        transition(session, run, RunStatus.INTERRUPTED, event_type="run.interrupted")
    else:
        transition(session, run, RunStatus.CANCEL_REQUESTED, event_type="run.cancel_requested")
        transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
    return True


class AssistantControllerExecutor:
    name = "assistant_controller"

    def execute(self, session, run):
        lock_task(session, run.task)
        if run.task.metadata_json.get("stop_requested_at") or run.status == "cancel_requested":
            if run.status != "cancel_requested":
                transition(session, run, RunStatus.CANCEL_REQUESTED, event_type="run.cancel_requested")
            transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
            return "done"
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        from datetime import datetime

        if utcnow() >= datetime.fromisoformat(run.parameters["execution_deadline_at"]):
            raise ValueError("Controller runtime budget exhausted; completed results are preserved")
        from app.studio_assistant import recover_studio_stops

        pending_stop, restored_stop = recover_studio_stops(session, run)
        if pending_stop:
            wait_for(session, run, pending_stop)
            return "waiting"
        state = run.metadata_json
        if state["controller_phase"] == "decision":
            decision = session.get(Run, state["decision_run_id"])
            valid_decision = (
                decision is not None
                and decision.parent_run_id == run.id
                and decision.task_id == run.task_id
                and decision.owner_id == run.owner_id
                and decision.conversation_id == run.conversation_id
                and decision.executor_type == "assistant_decision"
            )
            if restored_stop and valid_decision and decision.status in TERMINAL:
                # The saved decision predates the restored outcome. Keep its Run
                # in history and make any remaining choices from current state.
                if finish_stopped_studio(session, run, state["controller_steps"], replied=False):
                    return "done"
                decision_run(session, run, replaces=decision.id)
                return "waiting"
            if not valid_decision or decision.status != "succeeded":
                if valid_decision and decision.error_type == "ImageModelSelectionError":
                    from app.assistant_image_profiles import ImageModelSelectionError

                    raise ImageModelSelectionError(
                        decision.error_message or "The requested image model could not be verified."
                    )
                detail = (
                    decision.error_message[:400]
                    if valid_decision
                    else "The decision has no valid completed result"
                )
                raise ValueError(
                    "Controller decision failed: " + detail + ". Completed results remain available"
                )
            observations = decision.parameters.get("decision_context", {}).get("observations", [])
            if run.parameters.get("mcp_capabilities") is not None:
                if not controller_reply_sources_visible(session, run):
                    mark_failed(session, run, "ProviderError", REPLY_SOURCE_UNAVAILABLE)
                    return "done"
                withdrawn = withdrawn_observations(session, run, state.get("controller_steps", []))
                queued = decision.parameters.get("decision_context", {})
                if any(
                    item["index"] in withdrawn and item["status"] != "unavailable" for item in observations
                ) or any(
                    entries != queued.get(key, type(entries)())
                    for key, entries in decision_saved_sources(session, run, queued=queued).items()
                ):
                    # An authorized planner may have already used the now-withdrawn text.
                    decision_run(session, run, replaces=decision.id)
                    return "done"
            value = Decision.model_validate(decision.metadata_json["decision"])
            if not state.get("controller_outcomes") and value.outcomes:
                state = {**state, "controller_outcomes": [outcome.model_dump() for outcome in value.outcomes]}
                run.metadata_json = state
            proposed = (
                memory_query_guard(session, run, decision.parameters.get("decision_context", {}), value)
                if value.kind == "tool"
                else None
            )
            if proposed:
                state = {**state, "lookup_needs_detail": True, "proposed_web_query": proposed}
                value = Decision(
                    kind="clarify",
                    reason="Confirm memory use for web search",
                    response="This search may share saved details with external search engines. Send this query once?",
                )
            if value.kind == "tool":
                dispatch(session, run, value, selected_passage=decision.metadata_json.get("selected_passage"))
            else:
                response = message_for(session, run)
                response.content = value.response
                if proposed:
                    response.metadata_json = {**response.metadata_json, "proposed_web_query": proposed}
                response.metadata_json = {**response.metadata_json, "partial": False, "routing_only": False}
                if run.parameters.get("mcp_capabilities") is not None:
                    included = {item["index"] for item in observations if item["status"] != "unavailable"}
                    inherited = merged_reply_sources(
                        [
                            response.metadata_json,
                            *(
                                step["observation"]
                                for step in state.get("controller_steps", [])
                                if step["index"] in included and step.get("observation")
                            ),
                        ]
                    )
                    if inherited:
                        response.metadata_json = {
                            **response.metadata_json,
                            "inherited_reply_sources": inherited,
                        }
                memory = decision.parameters.get("decision_context", {}).get("saved_user_context")
                if memory:
                    response.metadata_json = {**response.metadata_json, "personal_memory": memory}
                run.metadata_json = {
                    **state,
                    "controller_phase": "finished",
                    "controller_outcome": value.kind,
                    **({"personal_memory": memory} if memory else {}),
                }
                transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
            return "done"
        if state["controller_phase"] == "tool":
            steps = list(state["controller_steps"])
            step = dict(steps[-1])
            active, result, blocking_edit = observation(session, run, step)
            if active:
                wait_for(session, run, active)
                return "waiting"
            step.update(observation=result, artifacts=result["artifacts"])
            steps[-1] = step
            run.metadata_json = {**state, "controller_steps": steps, "controller_phase": "decide"}
            append_event(
                session,
                run.id,
                "assistant.tool.observed",
                {"index": step["index"], "tool": step["tool"], "status": result["status"]},
            )
            if step["tool"] in {"avatar.adapt", "podcast.adapt"} and result["status"] != "succeeded":
                message = message_for(session, run)
                details = [error["error"] for error in result["errors"] if error.get("error")]
                podcast = step["tool"] == "podcast.adapt"
                message.content = (
                    "Could not complete the podcast. "
                    if podcast
                    else "Could not complete the talking avatar. "
                ) + (details[-1] if details else "Check the source and local media setup.")
                message.metadata_json = {**message.metadata_json, "partial": False, "routing_only": False}
                mark_failed(
                    session,
                    run,
                    "PodcastAdaptationFailed" if podcast else "AvatarAdaptationFailed",
                    message.content,
                )
                return "done"
            if blocking_edit is not None:
                message = message_for(session, run)
                message.content = blocking_edit.error_message
                message.metadata_json = {**message.metadata_json, "partial": False, "routing_only": False}
                mark_failed(session, run, "ImageEditNotVerified", message.content)
                return "done"
            replied = step["tool"] == "chat.reply" and result["status"] == "succeeded"
            if replied:
                message = message_for(session, run)
                message.content = "Completed." if len(steps) > 1 else ""
                message.metadata_json = {
                    **message.metadata_json,
                    "partial": False,
                    "controller_reply_delivered": True,
                }
                rows = subtree(session, run, step["run_id"])
                child_ids = [row.id for row in rows if row.executor_type == "chat"]
                for reply in session.scalars(
                    select(Message).where(Message.run_id.in_(child_ids), Message.role == "assistant")
                ):
                    reply.metadata_json = {
                        **reply.metadata_json,
                        "orchestration": True,
                        "controller_root_id": run.id,
                    }
                run.metadata_json = {
                    **run.metadata_json,
                    "controller_phase": "finished",
                    "controller_outcome": "replied",
                }
            if finish_stopped_studio(session, run, steps, replied):
                return "done"
            if replied:
                transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
                return "done"
        if len(run.metadata_json["controller_steps"]) >= MAX_STEPS:
            message = message_for(session, run)
            message.content = "The tool-step budget was reached. Completed results are preserved; describe what to continue next."
            message.metadata_json = {**message.metadata_json, "partial": False, "routing_only": False}
            run.metadata_json = {**run.metadata_json, "controller_outcome": "budget_exhausted"}
            run.error_type = "ControllerBudgetExceeded"
            run.error_message = message.content
            transition(session, run, RunStatus.FAILED, event_type="run.failed")
            return "done"
        decision_run(session, run)
        return "waiting"


class AssistantWebExecutor:
    name = "assistant_web"

    def execute(self, session, run):
        from app.http_fetch import execute_fetch
        from app.web_search import execute_search

        verify_wrapper(session, run)
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        session.commit()
        if run.parameters["tool"] in {"web.image_search", "web.image_import"}:
            from app.web_images import execute_images

            result = asyncio.run(execute_images(session, run))
        else:
            result = (
                asyncio.run(execute_search(session, run, run.parameters["arguments"]["query"]))
                if run.parameters["tool"] == "web.search"
                else asyncio.run(execute_fetch(session, run, run.parameters["urls"]))
            )
        session.refresh(run)
        if result is None or run.status == "cancel_requested":
            transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
        else:
            run.metadata_json = {**run.metadata_json, "controller_tool_result": result}
            transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
        return "done"


def verified_search_sources(session, run, item, value):
    """Carry source coordinates only from an owned, byte-verified search result.

    The artifact reader calls this after its frozen size/hash/file check. A JSON
    attachment or source_tool label alone cannot introduce network destinations.
    """
    from app.http_fetch import public_url

    artifact = session.get(Artifact, item["snapshot"]["id"])
    origin = session.get(Run, artifact.run_id) if artifact and artifact.run_id else None
    if (
        artifact is None
        or artifact.owner_id != run.owner_id
        or origin is None
        or origin.owner_id != run.owner_id
        or origin.conversation_id != run.conversation_id
        or origin.status != "succeeded"
        or not isinstance(value, dict)
    ):
        return []
    observed = origin.metadata_json.get("web_search")
    if (
        not isinstance(observed, dict)
        or observed.get("artifact_id") != artifact.id
        or not isinstance(value.get("sources"), list)
        or len(value["sources"]) > 5
        or value["sources"] != observed.get("sources")
    ):
        return []
    return [
        {"url": source["url"]}
        for source in value["sources"]
        if isinstance(source, dict) and public_url(source.get("url"))
    ]


class AssistantArtifactExecutor:
    name = "assistant_artifact"

    def execute(self, session, run):
        from app.chat_attachments import extract_pdf
        from app.paths import validate_relative
        from app.python_execution import read_owned_file

        verify_wrapper(session, run)
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        session.commit()
        results, public_sources = [], []
        for item in run.parameters["inputs"]:
            mime = item["mime_type"]
            if not readable_artifact(item):
                raise ValueError("Use image inspection or reviewed data tools for this artifact format")
            snapshot = item["snapshot"]
            validate_relative(snapshot["relative_path"])
            data = read_owned_file(
                snapshot["relative_path"],
                snapshot["size_bytes"],
                snapshot["sha256"],
                limit=131072,
                binary=True,
            )
            text = extract_pdf(data) if mime == "application/pdf" else data.decode("utf-8")
            keys = []
            section = run.parameters["arguments"].get("section")
            if mime == "application/json":
                value = json.loads(text)
                keys = list(value)[:100] if isinstance(value, dict) else []
                if section in {None, "sources"}:
                    public_sources.extend(verified_search_sources(session, run, item, value))
                if section is not None:
                    if not isinstance(value, dict) or section not in value:
                        raise ValueError("Choose an existing top-level JSON section")
                    text = json.dumps(value[section], ensure_ascii=False)
            elif section is not None:
                raise ValueError("A section is available only for JSON artifacts")
            results.append(
                {
                    "alias": item["alias"],
                    "sha256": snapshot["sha256"],
                    "text": text[:6000],
                    "truncated": len(text) > 6000,
                    "top_level_keys": keys,
                }
            )
        session.refresh(run)
        if run.status == "cancel_requested":
            transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
        else:
            run.metadata_json = {
                **run.metadata_json,
                "controller_tool_result": {"artifacts": results, "sources": public_sources},
            }
            append_event(session, run.id, "artifact.read", {"aliases": [item["alias"] for item in results]})
            transition(session, run, RunStatus.SUCCEEDED, event_type="run.completed")
        return "done"
