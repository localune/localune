"""Resolve a film's selected evidence and generated assets within its own turn."""

from uuid import UUID

from sqlalchemy import select

from app.models import Artifact


def selected_research(session, root, outcome):
    from app.assistant_controller import sources

    aliases = [a for a in outcome.get("source_inputs", []) if a.startswith("input:source:")]
    if not aliases or root.parameters.get("mcp_capabilities") is not None:
        return []
    links = sources(session, root)
    pages = {}
    for step in root.metadata_json.get("controller_steps", []):
        result = step.get("observation") or {}
        if step["tool"] != "web.read" or result.get("status") != "succeeded":
            continue
        for data in result.get("tool_data", []):
            for page in data.get("pages", []):
                url = page.get("url")
                if (
                    url
                    and page.get("status") == 200
                    and (page.get("text") or "").strip()
                    and any(links.get(a) == url and a in step["arguments"]["sources"] for a in aliases)
                ):
                    pages[url] = page["text"].strip()
    if outcome["studio"].get("generated_presenter") and any(links.get(a) not in pages for a in aliases):
        raise ValueError("Read each selected public source before production or ask for the missing facts")
    return [{"url": url, "text": text[: 6000 // len(pages)]} for url, text in pages.items()]


def create_portrait(session, wrapper):
    from app.image_models import choice, defaults
    from app.image_schema import ImageRequest
    from app.images import create_image_run

    params = wrapper.parameters
    model = choice(session, params.get("portrait_model") or defaults(session)["choices"]["t2i"])
    selection = {"backend": model["backend"]}
    if model["definition_id"]:
        selection["model_id"] = model["definition_id"]
    if model["backend"] in {"krea2", "juggernaut"}:
        selection["seed"] = UUID(wrapper.id).int % 2**31
    width, height = {"portrait": (864, 1536), "landscape": (1536, 864), "square": (1024, 1024)}[
        params["options"]["aspect"]
    ]
    prompt = (
        "Editorial photograph of one original fictional adult presenter. "
        + params["portrait_prompt"]
        + ". Chest-up portrait, centered, face toward camera, natural eye contact, visible lips, relaxed mouth, "
        "room above head, both shoulders in frame, soft directional studio light, realistic skin texture, "
        "clean background, no lettering or logos."
    )
    child = create_image_run(
        session, ImageRequest(mode="t2i", prompt=prompt, width=width, height=height, **selection)
    )
    child.parameters = {**child.parameters, "studio_material_id": wrapper.metadata_json["studio_material_id"]}
    return child


def resolve_presenter(session, wrapper):
    from app.studio_assistant import child_tasks
    from app.studio_presenter_sources import portrait_snapshot

    presenter = wrapper.parameters.get("presenter")
    if not wrapper.parameters.get("portrait_prompt"):
        return presenter
    child = next((r for k, r in child_tasks(session, wrapper) if k == "portrait"), None)
    if child is None or child.status != "succeeded":
        raise ValueError("The generated presenter portrait has not completed")
    images = list(
        session.scalars(
            select(Artifact).where(Artifact.run_id == child.id, Artifact.artifact_type == "image")
        )
    )
    if len(images) != 1 or images[0].owner_id != wrapper.owner_id:
        raise ValueError("Expected exactly one owned presenter portrait from this film")
    portrait_snapshot(session, images[0].id, verify=True)
    return {**presenter, "image_artifact_id": images[0].id}
