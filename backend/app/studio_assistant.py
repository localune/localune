"""One durable conversation tool composes the existing Studio production services.

Its model supplies editorial text and captured aliases, never task IDs or paths.
Waiting relinquishes the worker; only the complete owned MP4 fulfills the tool.
"""

from datetime import datetime, timedelta
from uuid import UUID, uuid5

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Artifact, Run, StudioRevision
from app.permissions import require
from app.runs import transition
from app.state import TERMINAL, RunStatus
from app.studio_assistant_contract import StudioCall, StudioIntent, reference_ids, selected_context
from app.studio_assistant_inputs import create_portrait, resolve_presenter, selected_research

NAME = "assistant_studio"
PERMISSIONS = ("filesystem_read", "workspace_write")


class StudioSourceUnavailable(ValueError):
    pass


def request_parameters(session, root, raw):
    from app.assistant_controller import missing_outcomes
    from app.assistant_controller_tools import catalog
    from app.studio_assistant_contract import exhausted_studio_outcomes, stopped_studio_outcomes

    args = StudioCall.model_validate(raw)
    outcomes = root.metadata_json.get("controller_outcomes", [])
    candidates = [i for i, o in enumerate(outcomes) if o["kind"] == "studio_material"]
    index = args.outcome_index
    if index is None:
        if len(candidates) != 1:
            raise ValueError("Choose the original Studio outcome_index")
        index = candidates[0]
    if index not in candidates:
        raise ValueError("Choose a requested Studio material outcome")
    outcome = outcomes[index]
    observations = [
        s["observation"] for s in root.metadata_json.get("controller_steps", []) if s.get("observation")
    ]
    if index in stopped_studio_outcomes(observations):
        raise ValueError("This Studio outcome was stopped in this turn. A new instruction can resume work.")
    if index in exhausted_studio_outcomes(observations):
        raise ValueError(
            "This Studio outcome exhausted its automatic attempts. Preserve completed work and explain the failed stage. Do not recreate the whole workflow with a paraphrase."
        )
    if not any(p.get("outcome_index") == index for p in missing_outcomes(observations, outcomes)):
        raise ValueError("This Studio outcome is already fulfilled")
    if root.parameters["controller_provider"].get("location") != "local":
        raise ValueError("Studio direction requires the selected local model")
    intent = StudioIntent.model_validate(outcome["studio"])
    source = None
    captured_source = None
    if intent.source_material:
        from app.studio_conversation import require_revision_grant, source_material

        capabilities = root.parameters.get("mcp_capabilities")
        require_revision_grant(capabilities)
        if root.parameters.get("controller_studio_revision_policy") != "source-v1":
            raise ValueError("This request did not capture Studio revision authority")
        captured_source = root.parameters.get("controller_studio_materials", {}).get(intent.source_material)
        if captured_source is None:
            raise ValueError("Choose a captured Studio material from this conversation")
        if len(args.instruction) > 8000:
            raise ValueError("Keep revision feedback within 8000 characters")
        try:
            source = source_material(
                session,
                captured_source,
                owner_id=root.owner_id,
                conversation_id=root.conversation_id,
                capabilities=capabilities,
            )
            chosen = selected_context(
                session, root.parameters.get("controller_creative_projects", {}), intent, source=source
            )
        except (ValueError, HTTPException, OSError) as exc:
            return {
                "controller_parent_id": root.id,
                "outcome_index": index,
                "studio_source_error": str(exc.detail) if isinstance(exc, HTTPException) else str(exc),
                "execution_deadline_at": root.parameters["execution_deadline_at"],
            }
    else:
        chosen = selected_context(session, root.parameters.get("controller_creative_projects", {}), intent)
    entries = catalog(session, root)
    required = [
        a for a in outcome.get("source_inputs", []) if entries.get(a, {}).get("type") in {"image", "video"}
    ]
    if captured_source:
        # The old exported film selects its editable material; it is not new B-roll.
        composite = {
            alias
            for alias, entry in entries.items()
            if entry.get("snapshot", {}).get("id") == captured_source["export_artifact_id"]
        }
        # Recent media may point to a subtitled derivative of the master.
        # Only the captured master authorizes the operation. Derivatives
        # can identify that same edit, never provide new media authority.
        for alias in set(required) | set(args.references):
            entry = entries.get(alias, {})
            identity = entry.get("snapshot", {}).get("id")
            if entry.get("type") != "video" or not identity or alias in composite:
                continue
            item = session.get(Artifact, identity)
            if (
                item
                and item.owner_id == root.owner_id
                and item.metadata_json.get("clean_video_id") == captured_source["export_artifact_id"]
                and item.metadata_json.get("studio_revision_id") == captured_source["revision_id"]
                and item.run_id
            ):
                origin = session.get(Run, item.run_id)
                if (
                    origin
                    and origin.owner_id == root.owner_id
                    and origin.status == "succeeded"
                    and origin.executor_type == "studio_subtitles"
                    and origin.parameters.get("source", {}).get("artifact_id")
                    == captured_source["export_artifact_id"]
                ):
                    composite.add(alias)
        required = [alias for alias in required if alias not in composite]
        if composite.intersection(args.references):
            raise ValueError(
                "Use source_material to revise this film; its completed shots are supplied automatically"
            )
    supplied = set(args.references) | ({args.presenter_reference} if args.presenter_reference else set())
    if not set(required).issubset(supplied):
        raise ValueError("Preserve the requested supplied Studio media references")
    references = reference_ids(session, owner_id=root.owner_id, entries=entries, aliases=args.references)
    from app.studio_audio_production import voice_sample
    from app.whole_avatars import FAST_PROFILE, PROFILE, Q4_PROFILE, QUALITY_PROFILE

    voice = None
    samples = {a for a in outcome.get("source_inputs", []) if entries.get(a, {}).get("type") == "audio"}
    if samples and samples != {args.voice_reference}:
        raise ValueError("Select the requested audio alias as voice_reference")
    if args.voice_reference:
        entry = entries.get(args.voice_reference)
        if not entry or entry["type"] != "audio" or args.voice_reference not in samples:
            raise ValueError("Choose the supplied voice sample from this film's requested audio inputs")
        # catalog() already checked this owner's exact captured snapshot and grants.
        voice = voice_sample(session, entry["snapshot"]["id"])
    presenter = None
    profiles = {"quality": QUALITY_PROFILE, "q4": Q4_PROFILE, "fast": FAST_PROFILE, "standard": PROFILE}
    portrait = {}
    if generated := intent.generated_presenter:
        if args.presenter_reference:
            raise ValueError("This film already requested an original presenter")
        portrait = {
            "portrait_prompt": " ".join(filter(None, [generated.casting, generated.portrait_prompt])),
            **({"voice_casting": generated.casting} if generated.casting and not voice else {}),
            **({"presenter_pace": generated.pace or "natural"} if not voice else {}),
            **({"cinematic": True} if generated.cinematic and generated.placement == "cutaways" else {}),
            **({"presenter_language": generated.language} if generated.language else {}),
            **({"presenter_speaker": generated.speaker} if generated.speaker and not voice else {}),
            "portrait_model": root.parameters.get("controller_image_catalog", {})
            .get("defaults", {})
            .get("choices", {})
            .get("t2i"),
        }
        presenter = {"placement": generated.placement, "generation_profile": profiles[generated.quality]}
    if args.presenter_reference:
        if entries.get(args.presenter_reference, {}).get("type") != "image":
            raise ValueError("Choose a supplied image alias for the presenter")
        image = reference_ids(
            session, owner_id=root.owner_id, entries=entries, aliases=[args.presenter_reference]
        )[0]
        presenter = {"image_artifact_id": image, "placement": args.presenter_placement or "auto"}
        if args.presenter_quality:
            presenter["generation_profile"] = profiles[args.presenter_quality]
    if (intent.diagram_revision or intent.subtitles_only) and (
        voice or presenter or references or args.voice_language
    ):
        raise ValueError("Use the existing film alone for a subtitle-only export")
    inherited_voice = None
    if not intent.subtitles_only and not voice and source and root.parameters.get("mcp_capabilities") is None:
        old = session.get(Run, captured_source["wrapper_id"])
        prior = old.metadata_json.get("original_voice") or old.parameters
        if prior.get("voice_sample") and chosen["options"]["audio"] in {"voice", "voice_music"}:
            inherited_voice = {
                "voice_sample": prior["voice_sample"],
                "voice_language": prior.get("voice_language"),
                "voice_engine": frozen_voice_engine(prior),
                **({"studio_cast": prior["studio_cast"]} if prior.get("studio_cast") else {}),
            }
    inherited_presenter = False
    if (
        presenter is None
        and not intent.subtitles_only
        and source
        and (source[2].parameters.get("presenter") or source[2].parameters.get("cutaways"))
    ):
        old_wrapper = session.get(Run, captured_source["wrapper_id"])
        if old_wrapper.parameters.get("presenter"):
            presenter = resolve_presenter(session, old_wrapper)
            inherited_presenter = True
    reference = {}
    if intent.reference_film:
        from app.studio_reference import bind

        reference = bind(root, intent, entries)
        bound = [item["artifact"]["id"] for item in reference.values() if "artifact" in item]
        if sorted(bound) != sorted(references) or voice or presenter or args.voice_language:
            raise ValueError("Only select the supplied reference and artwork for this montage")
    research = selected_research(session, root, outcome)
    if (voice or presenter or args.voice_language) and chosen["options"]["audio"] not in {
        "voice",
        "voice_music",
    }:
        raise ValueError("A speaking presenter or a voice sample requires narration")
    return {
        "controller_parent_id": root.id,
        "instruction": args.instruction,
        **({"reference_media": reference} if reference else {}),
        **({"subtitle_language": intent.subtitle_language} if intent.subtitle_language else {}),
        **({"subtitles_only": True} if intent.subtitles_only else {}),
        **portrait,
        **({"research": research} if research else {}),
        **({"narration_language": args.voice_language} if args.voice_language and not voice else {}),
        "title": args.title,
        "outcome_index": index,
        "reference_artifact_ids": references,
        **({"source_material": captured_source} if captured_source else {}),
        **({"presenter": presenter} if presenter else {}),
        **(
            {"voice_sample": voice, "voice_language": args.voice_language, "voice_engine": args.speech_engine}
            if voice
            else {}
        ),
        **(inherited_voice or {}),
        **({"studio_inherited_voice": True} if inherited_voice else {}),
        **({"studio_inherited_presenter": True} if inherited_presenter else {}),
        **chosen,
        "model": root.parameters["controller_request"]["model"],
        **(
            {
                "timing_policy": "speech"
                if presenter
                and presenter["placement"] == "cutaways"
                and intent.duration_seconds is None
                and not source
                and not chosen["creative_project_id"]
                else "fit"
            }
            if root.parameters.get("controller_studio_timing_policy") == "fit"
            else {}
        ),
        "execution_deadline_at": root.parameters["execution_deadline_at"],
    }


def frozen_voice_engine(params):
    # Existing requests chose Chatterbox for either explicit language.
    return params.get("voice_engine", "chatterbox" if params.get("voice_language") else "fish_s2_pro")


def production_voice(session, params, revision):
    from app.studio_audio_production import Voice, voice_sample
    from app.studio_schema import Storyboard

    sample = params.get("voice_sample")
    if not sample:
        return None
    identity = sample["artifact_id"]
    if voice_sample(session, identity, verify=True) != sample:
        raise ValueError("The chosen voice sample changed during planning")
    engine = frozen_voice_engine(params)
    if engine == "chatterbox":
        return Voice(engine=engine, language=params["voice_language"], reference_artifact_id=identity)
    delivery = Storyboard.model_validate(revision.storyboard).narration_delivery
    return Voice(engine=engine, reference_artifact_id=identity, **delivery.model_dump())


def child_tasks(session, wrapper):
    """Closed ordered stage receipt, also used by Stop; no model-chosen traversal."""
    receipts = wrapper.metadata_json.get("studio_assistant_children", [])
    stages = ["plan", *(["portrait"] if wrapper.parameters.get("portrait_prompt") else []), "production"]
    if wrapper.parameters.get("reference_media"):
        stages.insert(0, "reference")
    if wrapper.parameters.get("subtitles_only"):
        stages = []
    if wrapper.parameters.get("subtitle_language"):
        stages.append("subtitles")
    if [r["kind"] for r in receipts] != stages[: len(receipts)]:
        raise ValueError("Studio assistant child registry changed")
    result = []
    for receipt in receipts:
        primary = session.get(Run, receipt["run_id"])
        expected = {
            "reference": "studio_reference",
            "plan": "studio_director",
            "subtitles": "studio_subtitles",
            "portrait": "photo_pipe",
            "production": "studio_production_step",
        }.get(receipt["kind"])
        if not (
            expected
            and primary
            and primary.executor_type == expected
            and (
                receipt["kind"] != "portrait"
                or (primary.capability == "image.generate" and primary.parameters.get("mode") == "t2i")
            )
            and primary.parent_run_id == wrapper.id
            and primary.task_id == receipt["task_id"]
            and primary.task_id != wrapper.task_id
            and primary.owner_id == wrapper.owner_id
            and primary.parameters.get("studio_material_id")
            == (None if receipt["kind"] == "reference" else wrapper.metadata_json.get("studio_material_id"))
            and primary.conversation_id == wrapper.conversation_id
            and primary.task.conversation_id == wrapper.conversation_id
            and primary.task.owner_id == wrapper.owner_id
            and primary.task.metadata_json.get("studio_assistant_parent_id") == wrapper.id
        ):
            raise ValueError("Studio assistant child ownership changed")
        if receipt["kind"] == "production":
            from app.studio_production import root_run

            root_run(session, primary.id, wrapper.metadata_json.get("studio_material_id"))
        result.append((receipt["kind"], primary))
    return result


def recheck_director_source(session, run):
    wrapper = session.get(Run, run.parent_run_id) if run.parent_run_id else None
    if wrapper is None or wrapper.executor_type != NAME or not wrapper.parameters.get("source_material"):
        return
    from app.assistant_controller import verify_wrapper
    from app.studio_conversation import source_material

    controller = session.get(Run, wrapper.parent_run_id)
    if controller is None:
        raise ValueError("The Studio revision has no originating controller")
    capabilities = controller.parameters.get("mcp_capabilities")
    if capabilities is None:
        return
    verify_wrapper(session, wrapper)
    if ("plan", run) not in child_tasks(session, wrapper):
        raise ValueError("The director does not belong to this Studio revision")
    source_material(
        session,
        wrapper.parameters["source_material"],
        owner_id=run.owner_id,
        conversation_id=run.conversation_id,
        capabilities=capabilities,
        check_version=False,
        lock=False,
    )


def recheck_production_source(session, production):
    # Continuations share the production Task; only its primary Run links to the wrapper.
    wrapper_id = production.task.metadata_json.get("studio_assistant_parent_id")
    if wrapper_id is None and production.parent_run_id is None:
        return  # Standalone browser production.
    wrapper = session.get(Run, wrapper_id) if wrapper_id else None
    if wrapper is None or wrapper.id != production.parent_run_id or wrapper.executor_type != NAME:
        raise ValueError("Invalid Studio production wrapper binding")
    captured = wrapper.parameters.get("source_material")
    if not captured:
        return
    controller = session.get(Run, wrapper.parent_run_id) if wrapper.parent_run_id else None
    if controller is None or wrapper.parameters.get("controller_parent_id") != controller.id:
        raise ValueError("The Studio revision has no originating controller")
    capabilities = controller.parameters.get("mcp_capabilities")
    if capabilities is None:
        return  # Browser assistant revision.

    from app.assistant_controller import verify_wrapper
    from app.studio_conversation import require_library_sources, source_material

    verify_wrapper(session, wrapper)
    if ("production", production) not in child_tasks(session, wrapper):
        raise ValueError("The production does not belong to this Studio revision")
    try:
        source_material(
            session,
            captured,
            owner_id=production.owner_id,
            conversation_id=production.conversation_id,
            capabilities=capabilities,
            check_version=False,  # The revision itself may have advanced the material version.
            lock=False,  # The production worker already holds the Task write lock.
        )
        if wrapper.parameters.get("studio_inherited_presenter") and production.parameters["request"].get(
            "presenter"
        ):
            require_library_sources(
                session, production.owner_id, {wrapper.parameters["presenter"]["image_artifact_id"]}
            )
    except (ValueError, HTTPException, OSError) as exc:
        reason = str(exc.detail) if isinstance(exc, HTTPException) else str(exc)
        raise StudioSourceUnavailable(reason) from exc


def attach(session, wrapper, primary, kind):
    if any(k == kind for k, _ in child_tasks(session, wrapper)):
        raise ValueError("Studio assistant stage already published")
    if primary.owner_id != wrapper.owner_id or primary.task_id == wrapper.task_id:
        raise ValueError("Studio assistant requires a separate owned Task")
    primary.parent_run_id = wrapper.id
    primary.task.conversation_id = wrapper.conversation_id
    primary.task.metadata_json = {**primary.task.metadata_json, "studio_assistant_parent_id": wrapper.id}
    for child in session.scalars(select(Run).where(Run.task_id == primary.task_id)):
        child.conversation_id = wrapper.conversation_id
        deadline = min(
            datetime.fromisoformat(
                child.parameters.get("execution_deadline_at", wrapper.parameters["execution_deadline_at"])
            ),
            datetime.fromisoformat(wrapper.parameters["execution_deadline_at"]),
        )
        child.parameters = {**child.parameters, "execution_deadline_at": deadline.isoformat()}
    wrapper.metadata_json = {
        **wrapper.metadata_json,
        "studio_assistant_children": [
            *wrapper.metadata_json.get("studio_assistant_children", []),
            {"kind": kind, "task_id": primary.task_id, "run_id": primary.id},
        ],
    }


def stage_runs(session, kind, primary):
    if kind == "production":
        from app.studio_production import all_runs

        rows = all_runs(session, primary)
    else:
        rows = list(session.scalars(select(Run).where(Run.task_id == primary.task_id)))
    if any(run.owner_id != primary.owner_id for run in rows):
        raise ValueError("Studio stage crossed its owner boundary")
    return rows


def recorded_final_output(session, wrapper, *, clean=False):
    """Find a registered, completed export, including an unavailable Library record."""
    from app.assistant_controller import verify_wrapper
    from app.studio_production import registered_export_run

    if (
        wrapper.executor_type != NAME
        or wrapper.parent_run_id is None
        or wrapper.parameters.get("controller_parent_id") != wrapper.parent_run_id
    ):
        raise ValueError("Invalid Studio controller binding")
    verify_wrapper(session, wrapper)
    children = child_tasks(session, wrapper)
    if not clean and wrapper.parameters.get("subtitle_language"):
        if not children or children[-1][0] != "subtitles":
            return None
        render = children[-1][1]
        if (
            render.status != "succeeded"
            or render.parameters.get("subtitle_language") != wrapper.parameters["subtitle_language"]
        ):
            return None
    else:
        production = next((p for k, p in children if k == "production"), None)
        if production is None:
            return None
        rows = stage_runs(session, "production", production)
        if any(r.status != "succeeded" for r in rows):
            return None
        render = registered_export_run(production, rows)
        if render is None:
            return None
    query = select(Artifact).where(
        Artifact.run_id == render.id, Artifact.artifact_type == "video", Artifact.mime_type == "video/mp4"
    )
    if wrapper.status == "canceled":
        stopped_at = wrapper.cancellation_requested_at or wrapper.finished_at
        if stopped_at is None or render.finished_at is None or render.finished_at > stopped_at:
            return None
        query = query.where(Artifact.created_at <= stopped_at)
    outputs = list(session.scalars(query))
    if not outputs:
        return None
    if len(outputs) != 1:
        raise ValueError("A complete Studio export must have one final MP4")
    output = outputs[0]
    if output.owner_id != wrapper.owner_id:
        raise ValueError("Studio final output owner changed")
    if not output.relative_path.startswith("artifacts/") or any(
        output.metadata_json.get(key) for key in ("partial", "internal_media", "internal_data_output")
    ):
        return None
    return output


def available_final_output(session, output):
    from app.studio_production import complete_media

    if output is None or output.trashed_at or output.purged_at or output.purge_run_id:
        return None
    complete_media(session, output.id, "video")
    return output


def final_output(session, wrapper, *, clean=False):
    return available_final_output(session, recorded_final_output(session, wrapper, clean=clean))


def studio_result_data(session, wrapper, output):
    params = wrapper.parameters
    return {
        "material_id": wrapper.metadata_json["studio_material_id"],
        "revision_id": session.get(Run, output.run_id).parameters["studio_revision_id"],
        "outcome_index": params["outcome_index"],
        "options": params["options"],
        "project": params["project_snapshot"].get("name"),
        "artifact_id": output.id,
        "requested_duration_seconds": params["options"]["duration_seconds"],
        "actual_duration_seconds": output.metadata_json["frames"] / 30
        if isinstance(output.metadata_json.get("frames"), int) and output.metadata_json.get("fps") == 30
        else None,
    }


def enqueue_subtitles(session, wrapper, source):
    from app.assistant_controller import wait_for
    from app.studio_subtitles import create_subtitles

    task = create_subtitles(session, wrapper, source)
    attach(session, wrapper, task, "subtitles")
    wait_for(session, wrapper, stage_runs(session, "subtitles", task))
    session.commit()
    return "done"


class AssistantStudioExecutor:
    name = NAME

    def execute(self, session, run):
        from app.assistant_controller import verify_wrapper, wait_for
        from app.studio_director import create_plan
        from app.studio_materials import create_material
        from app.studio_production import Produce, create_production
        from app.studio_schema import Create, PlanRequest
        from app.task_control import lock_task

        for permission in PERMISSIONS:
            require(run.effective_permissions, permission)
        claim = run.worker_id, run.claimed_at
        lock_task(session, run.task)
        session.refresh(run)
        if (run.worker_id, run.claimed_at) != claim:
            return "done"
        if run.status == "cancel_requested" or run.task.metadata_json.get("stop_requested_at"):
            transition(session, run, RunStatus.CANCELED, event_type="run.canceled")
            return "done"
        verify_wrapper(session, run)
        transition(session, run, RunStatus.PREPARING, event_type="executor.preparing")
        transition(session, run, RunStatus.RUNNING, event_type="executor.started")
        params = run.parameters
        kids = child_tasks(session, run)
        if params.get("studio_source_error"):
            raise StudioSourceUnavailable(params["studio_source_error"])
        if not kids and params.get("reference_media"):
            from app.studio_reference import enqueue

            inspection = enqueue(session, run)
            attach(session, run, inspection, "reference")
            kids = child_tasks(session, run)
        inspected = dict(kids).get("reference")
        if not kids or (
            len(kids) == 1
            and inspected
            and all(r.status == "succeeded" for r in stage_runs(session, "reference", inspected))
        ):
            from app.assistant_controller_tools import catalog
            from app.chat_providers import snapshot_provider
            from app.models import Conversation

            controller = session.get(Run, params["controller_parent_id"])
            frozen_provider = controller.parameters["controller_provider"]
            current_provider = snapshot_provider(
                session, session.get(Conversation, controller.conversation_id)
            )
            fields = ("provider", "provider_id", "location", "secret_ref", "provider_config_version")
            if any(current_provider.get(k) != frozen_provider.get(k) for k in fields):
                raise ValueError("The selected provider changed before Studio planning")
            # A managed model legitimately changes pending -> actual endpoint
            # when the controller's inference prerequisite finishes loading.
            # prepare_consumer resolves the same frozen model selection again.
            if (
                not str(frozen_provider["endpoint"]).startswith("llamacpp:")
                and current_provider["endpoint"] != frozen_provider["endpoint"]
            ):
                raise ValueError("The selected provider endpoint changed before Studio planning")
            intent = StudioIntent.model_validate(
                controller.metadata_json["controller_outcomes"][params["outcome_index"]]["studio"]
            )
            source = None
            if params.get("source_material"):
                from app.studio_conversation import source_material

                try:
                    source = source_material(
                        session,
                        params["source_material"],
                        owner_id=run.owner_id,
                        conversation_id=run.conversation_id,
                        capabilities=controller.parameters.get("mcp_capabilities"),
                    )
                    selected_context(
                        session,
                        controller.parameters.get("controller_creative_projects", {}),
                        intent,
                        source=source,
                    )
                except (ValueError, HTTPException, OSError) as exc:
                    raise StudioSourceUnavailable(str(exc)) from exc
            else:
                selected_context(
                    session, controller.parameters.get("controller_creative_projects", {}), intent
                )
            aliases = next(
                s["arguments"]["references"]
                for s in controller.metadata_json["controller_steps"]
                if s["run_id"] == run.id
            )
            if (
                reference_ids(
                    session, owner_id=run.owner_id, entries=catalog(session, controller), aliases=aliases
                )
                != params["reference_artifact_ids"]
            ):
                raise ValueError("The frozen Studio references changed")
            if params.get("subtitles_only"):
                if (
                    not source
                    or not intent.subtitles_only
                    or intent.subtitle_language != params.get("subtitle_language")
                ):
                    raise ValueError("Choose a captured film and subtitle language")
                run.metadata_json = {**run.metadata_json, "studio_material_id": source[0].id}
                return enqueue_subtitles(
                    session, run, session.get(Artifact, params["source_material"]["export_artifact_id"])
                )
            # One transaction publishes material, planning Task and the receipt.
            from app.studio_revision_reuse import audio_contract

            if params.get("presenter_speaker") and controller.parameters.get("mcp_capabilities") is None:
                from app.studio_cast import bind_voice

                bind_voice(session, run)
            coverage = {}
            if params.get("cinematic"):
                from app.video import capabilities as video_capabilities

                available = video_capabilities()
                motion = available.get("available") and "generate" in available.get("modes", [])
                coverage = {"cinematic_insert": "video" if motion else "image"}
            visual_inputs = []
            if source:
                from app.studio_conversation import prior_visuals

                visual_inputs = prior_visuals(session, source[1], source[2])
            plan_references = list(
                dict.fromkeys([*params["reference_artifact_ids"], *(v["artifact_id"] for v in visual_inputs)])
            )
            if inspected:
                from app.studio_reference import verify

                verify(session, inspected)
                card = inspected.metadata_json.get("brand_card")
                plan_references = [card] if card else []
                coverage = {
                    "reference_profile": inspected.metadata_json["reference_profile"],
                    "brand_card": card,
                }
            if len(plan_references) > 12:
                raise ValueError("Choose a source edit with at most twelve distinct visual references")
            parent = None
            brief = source[1].brief if source else params["instruction"]
            if source and params["creative_project_id"] == source[0].creative_project_id:
                material, parent, _ = source
            else:
                material = create_material(
                    session,
                    Create(
                        client_request_id=uuid5(UUID(run.id), "material"),
                        title=params["title"],
                        brief=brief,
                        creative_project_id=params["creative_project_id"],
                        options=params["options"],
                    ),
                )
                if source:
                    from app.studio_materials import digest, publish_revision
                    from app.studio_schema import Storyboard

                    original = source[1]
                    parent = publish_revision(
                        session,
                        material,
                        Storyboard.model_validate(original.storyboard),
                        client_request_id=uuid5(UUID(run.id), "source-copy"),
                        request_sha256=digest(params["source_material"]),
                        frozen={
                            "brief": original.brief,
                            "options": original.options,
                            "project_snapshot": original.project_snapshot,
                        },
                    )
            run.metadata_json = {**run.metadata_json, "studio_material_id": material.id}
            if source:
                run.metadata_json = {
                    **run.metadata_json,
                    "studio_source_material_id": source[0].id,
                    "studio_source_revision_id": source[1].id,
                }
            plan = create_plan(
                session,
                material.id,
                PlanRequest(
                    client_request_id=uuid5(UUID(run.id), "plan"),
                    expected_version=material.version,
                    model=params["model"],
                    parent_revision_id=parent.id if parent else None,
                    feedback=params["instruction"] if source else "",
                    reference_artifact_ids=plan_references,
                ),
                provider_snapshot=frozen_provider,
                frozen={
                    "brief": brief,
                    **coverage,
                    **(
                        {"timed_cast": True}
                        if run.metadata_json.get("original_voice", {}).get("studio_cast")
                        and params.get("timing_policy") == "fit"
                        else {}
                    ),
                    **(
                        {"narration_language": params["presenter_language"]}
                        if params.get("presenter_language")
                        else {}
                    ),
                    **({"original_narration": True} if intent.original_narration and not source else {}),
                    **(
                        {"generated_host": params["portrait_prompt"]} if params.get("portrait_prompt") else {}
                    ),
                    **{
                        k: params[k]
                        for k in ("research", "narration_language", "voice_casting", "presenter_pace")
                        if k in params
                    },
                    "options": params["options"],
                    "project_snapshot": params["project_snapshot"],
                    **(
                        {"cutaways": True, "original_request": controller.parameters["content"][:10000]}
                        if params.get("presenter", {}).get("placement") == "cutaways"
                        else {}
                    ),
                    **(
                        {
                            "prior_visuals": [
                                {"scene": v["scene"], "artifact_id": v["artifact_id"]} for v in visual_inputs
                            ],
                            "existing_visuals_only": not intent.refresh_visuals,
                            **({"diagram_revision": True} if intent.diagram_revision else {}),
                            "fit_duration": intent.duration_seconds is not None,
                            **(
                                {"preserved_audio": audio_contract(source[1])}
                                if not intent.refresh_audio
                                and (not params.get("voice_sample") or params.get("studio_inherited_voice"))
                                and intent.duration_seconds is None
                                and intent.audio in {None, source[1].options["audio"]}
                                else {}
                            ),
                        }
                        if source
                        else {}
                    ),
                },
            )
            attach(session, run, plan, "plan")
            kids = child_tasks(session, run)
        kind, primary = kids[-1]
        rows = stage_runs(session, kind, primary)
        active = [r for r in rows if r.status not in TERMINAL]
        if active:
            wait_for(session, run, active)
        else:
            if any(r.status != "succeeded" for r in rows):
                failures = [r for r in rows if r.error_message]
                failure = next((r for r in failures if r.error_type != "PrerequisiteFailed"), None)
                failure = failure or next(iter(failures), None)
                reason = (
                    f"{failure.executor_type}: {failure.error_message[:1000]}"
                    if failure
                    else "A required Run did not finish successfully"
                )
                if (
                    failure
                    and failure.executor_type == "motion_render"
                    and "VIDEO_EXTRACTION_FAILED" in failure.error_message
                ):
                    # The isolated renderer has already handled eligible retries.
                    reason = (
                        "The final export could not extract video frames. "
                        "Preserve the takes and soundtrack. Retry the export in Studio"
                    )
                error = (
                    StudioSourceUnavailable
                    if failure and failure.error_type == "StudioSourceUnavailable"
                    else ValueError
                )
                raise error(f"Studio {kind} did not complete: {reason}. Finished results remain available.")
            if kind in {"plan", "portrait"}:
                revision = session.scalar(
                    select(StudioRevision).where(StudioRevision.source_run_id == dict(kids)["plan"].id)
                )
                if revision is None or revision.material_id != run.metadata_json["studio_material_id"]:
                    raise ValueError("The completed Studio storyboard is missing")
                # Cold native metadata verification is transient and starts no
                # generation. Keep the completed plan, release the worker slot
                # and use ordinary durable admission backoff before trying again.
                from app import studio_render
                from app.db import utcnow
                from app.events import append_event
                from app.resources import defer_resource_run

                readiness = studio_render.capabilities()
                clock = "studio_renderer_check_started_at"
                budget = timedelta(minutes=2)
                if (
                    readiness.get("available")
                    and params.get("presenter")
                    and not params.get("studio_inherited_presenter")
                ):
                    from app import whole_avatars

                    generation = params["presenter"].get("generation_profile", whole_avatars.PROFILE)
                    selected = whole_avatars.select_profile(whole_avatars.capabilities(), generation)
                    if selected.get("readiness") == "checking":
                        # The host verifies several multi-GB weights serially.
                        # Give each stage its own clock, independent of the renderer.
                        readiness = selected
                        clock = "studio_avatar_check_started_at"
                        budget = timedelta(minutes=10)
                    elif params.get("portrait_prompt") and not selected.get("available"):
                        raise ValueError(
                            selected.get("reason")
                            or "Prepare the selected avatar model before generating a presenter"
                        )
                if not readiness.get("available") and readiness.get("readiness") == "checking":
                    started = run.metadata_json.get(clock)
                    if started and utcnow() - datetime.fromisoformat(started) > budget:
                        raise ValueError(
                            "Studio runtime verification did not finish; inspect its readiness before continuing"
                        )
                    run.metadata_json = {
                        **run.metadata_json,
                        clock: started or utcnow().isoformat(),
                    }
                    defer_resource_run(run)
                    append_event(
                        session,
                        run.id,
                        "studio.renderer.verifying",
                        {"reason": readiness.get("reason", "Checking the isolated renderer")},
                    )
                    wait_for(session, run, [])
                    session.commit()
                    return "done"
                if params.get("portrait_prompt") and not readiness.get("available"):
                    raise ValueError(
                        readiness.get("reason") or "Prepare the Studio renderer before generating a presenter"
                    )
                if kind == "plan" and params.get("portrait_prompt"):
                    portrait = create_portrait(session, run)
                    attach(session, run, portrait, "portrait")
                    wait_for(session, run, stage_runs(session, "portrait", portrait))
                    session.commit()
                    return "done"
                reuse_export = None
                if params.get("source_material"):
                    from app.studio_conversation import require_library_sources, source_material
                    from app.studio_revision_reuse import audio_contract

                    controller = session.get(Run, params["controller_parent_id"])
                    capabilities = controller.parameters.get("mcp_capabilities")
                    reuse_candidate = (
                        not params.get("voice_sample") or params.get("studio_inherited_voice")
                    ) and (not params.get("presenter") or params.get("studio_inherited_presenter"))
                    if capabilities is not None or reuse_candidate:
                        try:
                            _, old_revision, old_render = source_material(
                                session,
                                params["source_material"],
                                owner_id=run.owner_id,
                                conversation_id=run.conversation_id,
                                capabilities=capabilities,
                                check_version=False,
                            )
                        except (ValueError, HTTPException, OSError) as exc:
                            raise StudioSourceUnavailable(str(exc)) from exc
                        if reuse_candidate and audio_contract(old_revision) == audio_contract(revision):
                            reuse_export = old_render.id
                        elif (
                            old_render.parameters.get("presenter") or old_render.parameters.get("cutaways")
                        ) and not params.get("presenter"):
                            raise ValueError(
                                "The revised narration needs a new presenter take; choose its portrait before producing it"
                            )
                    if (
                        capabilities is not None
                        and params.get("studio_inherited_presenter")
                        and not reuse_export
                    ):
                        try:
                            require_library_sources(
                                session, run.owner_id, {params["presenter"]["image_artifact_id"]}
                            )
                        except ValueError as exc:
                            raise StudioSourceUnavailable(str(exc)) from exc
                production = create_production(
                    session,
                    revision.material_id,
                    Produce(
                        client_request_id=uuid5(UUID(run.id), "production"),
                        revision_id=revision.id,
                        reuse_export_run_id=reuse_export,
                        presenter=None if reuse_export else resolve_presenter(session, run),
                        voice=None
                        if reuse_export
                        else production_voice(
                            session, run.metadata_json.get("original_voice") or params, revision
                        ),
                        timing_policy=run.parameters.get("timing_policy"),
                    ),
                )
                if params.get("reference_media"):
                    production.parameters = {**production.parameters, "review_montage": True}
                attach(session, run, production, "production")
                wait_for(session, run, stage_runs(session, "production", production))
            else:
                if kind == "production" and params.get("subtitle_language"):
                    return enqueue_subtitles(session, run, final_output(session, run, clean=True))
                output = final_output(session, run)
                if output is None:
                    raise ValueError("Studio production has no complete final film")
                run.metadata_json = {
                    **run.metadata_json,
                    "controller_tool_result": studio_result_data(session, run, output),
                }
                run.summary = "Complete Studio film is ready"
                transition(session, run, RunStatus.SUCCEEDED, event_type="studio.assistant.completed")
        session.commit()
        return "done"


def stopped_studio_stage(session, children):
    from app.studio_production import production_progress
    from app.task_control import unconfirmed_stop_run

    if not children:
        return None
    kind, primary = children[-1]
    runs = stage_runs(session, kind, primary)
    if any(run.status not in TERMINAL for run in runs):
        return None
    unconfirmed = unconfirmed_stop_run(primary, runs)
    if unconfirmed is not None:
        return unconfirmed, "interrupted"
    if kind == "production":
        status, _, stopped = production_progress(session, primary, runs)
        if status == "canceled":
            return stopped if stopped and stopped.status == "canceled" else primary, status
    elif stopped := next((run for run in runs if run.status == "canceled"), None):
        return stopped, "canceled"
    return None


def recover_studio_stops(session, root):
    """Recheck older failed observations using the turn's own Studio registry."""
    saved = root.metadata_json.get("controller_steps", [])
    steps = list(saved)
    restored = False
    pending = {}
    for index, step in enumerate(saved):
        prior = step.get("observation") or {}
        if step["tool"] != "studio.produce" or prior.get("status") != "failed":
            continue
        # Older code could store an ordinary failure with the coordinator's
        # canceled state before inspecting its descendants.
        if "studio_stop" in prior and (
            prior["studio_stop"]
            or all(error.get("status") != "canceled" for error in prior.get("errors", []))
        ):
            continue
        active, current = observed_result(session, root, step)
        pending.update((run.id, run) for run in active)
        if current is None:
            continue
        stop = current.get("studio_stop")
        observed = {**prior, "studio_stop": stop}
        if stop:
            restored = True
            observed["errors"] = current["errors"]
        steps[index] = {**step, "observation": observed}
    if pending:
        return list(pending.values()), False
    if steps != saved:
        root.metadata_json = {**root.metadata_json, "controller_steps": steps}
    return [], restored


def observed_result(session, root, step):
    from app.assistant_controller import verify_wrapper
    from app.assistant_controller_tools import subtree
    from app.task_control import cancel_studio_work, unconfirmed_stop_run

    rows = subtree(session, root, step["run_id"])
    wrapper = rows[0]
    if (
        wrapper.executor_type != NAME
        or wrapper.parent_run_id != root.id
        or wrapper.task_id != root.task_id
        or wrapper.parameters.get("controller_parent_id") != root.id
        or len(rows) != 1
    ):
        raise ValueError("Studio observation requires its composed tool")
    verify_wrapper(session, wrapper)
    if wrapper.status not in TERMINAL:
        return [wrapper], None
    recorded = (
        recorded_final_output(session, wrapper) if wrapper.status in {"succeeded", "canceled"} else None
    )
    output = available_final_output(session, recorded)
    succeeded = output is not None or (wrapper.status == "canceled" and recorded is not None)
    children = [] if succeeded else child_tasks(session, wrapper)
    if wrapper.status == "canceled" and not succeeded:
        # Also apply a Stop saved by an older worker before it forwarded the
        # request to the registered child Tasks.
        cancel_studio_work(session, wrapper)
        stages = [run for kind, primary in children for run in stage_runs(session, kind, primary)]
        # A shared startup can be retained for another consumer by Task Stop.
        active = [
            run for run in stages if run.status not in TERMINAL and run.cancellation_requested_at is not None
        ]
        if active:
            return active, None
        unconfirmed = unconfirmed_stop_run(wrapper, stages)
        stopped = (unconfirmed, "interrupted") if unconfirmed else (wrapper, "canceled")
    else:
        stopped = stopped_studio_stage(session, children)
    failure, failure_status = stopped if stopped else (wrapper, wrapper.status)
    failure_message = (
        "A required Studio stage was canceled."
        if failure_status == "canceled"
        else failure.error_message[:1000] or "The complete film was not produced"
    )
    aliases = (
        []
        if output is None
        else [
            {
                "alias": f"step:{step['index']}:video:1",
                "snapshot": {
                    "id": output.id,
                    "sha256": output.sha256,
                    "relative_path": output.relative_path,
                    "size_bytes": output.size_bytes,
                },
            }
        ]
    )
    return [], {
        "tool": "studio.produce",
        "status": "succeeded" if succeeded else "failed",
        "summaries": (
            ["The completed film's Library file is unavailable."]
            if succeeded and output is None
            else [wrapper.summary]
            if wrapper.summary
            else []
        ),
        "responses": [],
        "errors": []
        if succeeded
        else [
            {
                "capability": "studio.produce",
                "status": failure_status,
                "error": failure_message,
            }
        ],
        "artifacts": aliases,
        "produced_types": ["video"] if succeeded else [],
        "tool_data": (
            [
                wrapper.metadata_json.get("controller_tool_result")
                or studio_result_data(session, wrapper, output)
            ]
            if output is not None
            else []
        ),
        "agent_ids": [],
        "studio_outcome_index": wrapper.parameters["outcome_index"],
        **(
            {"studio_stop": {"status": failure_status, "run_id": failure.id} if stopped else None}
            if not succeeded
            else {}
        ),
        **(
            {"studio_attempt_exhausted": True}
            if wrapper.error_type == "StudioSourceUnavailable"
            or (
                not succeeded
                and any(
                    kind == "subtitles" or (kind == "production" and child.metadata_json.get("render_run_id"))
                    for kind, child in children
                )
            )
            or any(
                kind == "plan"
                and child.status == "failed"
                and child.metadata_json.get("studio_planning_exhausted") is True
                for kind, child in children
            )
            else {}
        ),
    }
