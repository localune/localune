"""Private semantic Studio coordinates; no execution or model-generated authority.

The assistant workflow bridge must be qualified before advertising a Studio tool.
These boundaries retain one frozen brand/options source and canonical media aliases.
"""

import json
from copy import deepcopy
from typing import Annotated, Literal

from pydantic import Field, StrictBool, model_validator
from sqlalchemy import select

from app.creative_projects import Defaults, get_project, snapshot
from app.models import Artifact, CreativeProject
from app.studio_materials import source_snapshot
from app.studio_schema import Fields, NarrationWords, StudioOptions

Alias = Annotated[str, Field(min_length=1, max_length=100)]
MAX_PROJECTS = 20
CONTEXT_BYTES = 24000


ORIGINAL_PRESENTER_GUIDANCE = """For a new promotional film or commercial inspired by a supplied video, use ONE studio_material. Set studio.reference_film to its exact supplied URL alias or video alias, studio.brand_logo to the supplied logo image or direct URL alias when provided, and include both aliases in source_inputs. These are input aliases, never raw URLs. Use format film, landscape, audio music unless explicitly requested otherwise. A reference montage has no narrator by default. To include a requested voiceover put the exact user phrase requesting it into studio.voiceover_quote. Omit duration_seconds if unspecified. An attached logo is not a request for image editing. Use this only to study a reference's style for a fresh film, never for a factual website, editing an existing video or just describing a link.
Set studio.original_narration=true only when writing a completely new spoken script. An exact opening or closing line inside an otherwise new script still counts as original. Omit for revisions, fully supplied scripts, silent or music-only films.
To fix or illustrate countable diagram elements in teaching slides or generated pictures in a finished film while preserving the original timing, footage and soundtrack, use studio.diagram_revision=true, source_material and project_resolution=inherit. May include subtitle_language. Never use for other edits.
For subtitles on a narrated film set studio.subtitle_language to the requested subtitle language code (lowercase ISO, e.g. es). This is one studio_material outcome including the selectable subtitle track. Spoken language is independent. Omit subtitle_language for a clean film. To add or translate subtitles on a previous Studio film without changing the edit set ONLY source_material (the supplied material alias), project_resolution=inherit, subtitles_only=true and subtitle_language. No new script, dubbing, portrait or render is needed.
When the user asks for an original virtual talking presenter in a new edited film without supplying a portrait, set studio.generated_presenter={"speaker":"male","language":"en","cinematic":true,"casting":"short English description of the same fictional adult for portrait and voice, including gender, age and delivery","portrait_prompt":"English visual description of wardrobe, setting and lighting","placement":"cutaways","quality":"quality"}. Set speaker to male or female to fit the brief and language to the lowercase ISO code of the spoken language. The two original studio voices are a warm, intimate baritone and a bright, animated alto. Match casting, speaker, portrait and script. Choose one concise casting direction with personality and delivery. Choose cinematic=true for a polished commercial or other films calling for cinematic inserts along with graphics. Omit for a simple talking head, slides, animation only or other restricted visual requests. Set generated_presenter.pace only for an explicitly requested change in speaking speed. Visual energy and emotion do not imply faster audio. Use cutaways for animated inserts or auto for an overlay. This is one narrated studio_material. Include relevant supplied public website aliases in source_inputs. No voice sample is needed for original speech. Omit generated_presenter for ordinary narration, supplied presenters, specific real people or revisions. Never invent aliases.
"""


class GeneratedPresenter(Fields):
    cinematic: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    speaker: Literal["female", "male"] | None = Field(default=None, exclude_if=lambda v: v is None)
    language: str | None = Field(
        default=None,
        min_length=2,
        max_length=12,
        pattern=r"^[a-z]{2,3}(-[A-Za-z]{2,8})?$",
        exclude_if=lambda v: v is None,
    )
    pace: Literal["natural", "slow", "fast"] | None = Field(default=None, exclude_if=lambda v: v is None)
    casting: str | None = Field(
        default=None,
        min_length=1,
        max_length=320,
        pattern=r"^[^\[\]\r\n\p{C}]+$",
        exclude_if=lambda v: v is None,
    )
    portrait_prompt: str = Field(min_length=1, max_length=800)
    quality: Literal["quality", "q4", "standard", "fast"] = "quality"
    placement: Literal["auto", "right", "bottom", "cutaways"] = "cutaways"


class StudioIntent(Fields):
    voiceover_quote: str | None = Field(
        default=None, min_length=1, max_length=256, exclude_if=lambda v: v is None
    )
    reference_film: Alias | None = Field(default=None, exclude_if=lambda v: v is None)
    brand_logo: Alias | None = Field(default=None, exclude_if=lambda v: v is None)
    subtitle_language: str | None = Field(
        default=None, pattern=r"^[a-z]{2,3}(-[a-zA-Z0-9]{2,8}){0,2}$", exclude_if=lambda v: v is None
    )
    diagram_revision: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    subtitles_only: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    original_narration: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    generated_presenter: GeneratedPresenter | None = Field(default=None, exclude_if=lambda v: v is None)
    project: Alias | None = None
    project_resolution: Literal["standalone", "selected", "clarify", "inherit"] = "standalone"
    source_material: Alias | None = Field(default=None, exclude_if=lambda v: v is None)
    clear_narration_words: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    refresh_visuals: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    refresh_audio: StrictBool = Field(default=False, exclude_if=lambda v: not v)
    format: Literal["reel", "presentation", "film"] | None = None
    aspect: Literal["portrait", "landscape", "square"] | None = None
    audio: Literal["voice_music", "voice", "music", "silent"] | None = None
    duration_seconds: int | None = Field(default=None, ge=5, le=600, strict=True)
    narration_words_quote: str | None = Field(
        default=None,
        min_length=1,
        max_length=256,
        exclude_if=lambda v: v is None,
        description="Exact short quote requesting a word count, only if the user specified one.",
    )
    narration_words: NarrationWords | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def resolved(self):
        if self.brand_logo and (not self.reference_film or self.brand_logo == self.reference_film):
            raise ValueError("Choose distinct reference film and logo inputs")
        if self.reference_film and (self.source_material or self.generated_presenter):
            raise ValueError("Use a new montage without presenter or previous material")
        if self.voiceover_quote and (not self.reference_film or self.audio not in {"voice", "voice_music"}):
            raise ValueError("Only quote a requested reference film voiceover")
        if self.subtitle_language and self.audio in {"silent", "music"}:
            raise ValueError("Subtitles need a narrated Studio film")
        if self.diagram_revision and (self.subtitles_only or not self.source_material):
            raise ValueError("A graphics revision needs a source edit")
        if self.subtitles_only or self.diagram_revision:
            if (
                not self.source_material
                or (self.subtitles_only and not self.subtitle_language)
                or self.project_resolution not in {"inherit", "standalone"}
            ):
                raise ValueError("Choose a completed film and subtitle language")
            if any(
                (
                    self.clear_narration_words,
                    self.generated_presenter,
                    self.original_narration,
                    self.refresh_visuals,
                    self.refresh_audio,
                    self.narration_words,
                    self.narration_words_quote,
                    self.format,
                    self.aspect,
                    self.duration_seconds,
                    self.audio,
                )
            ):
                raise ValueError("Keep the edit and sound unchanged for this operation")
            self.project_resolution = "inherit"
        if self.generated_presenter:
            if self.source_material or self.audio in {"silent", "music"}:
                raise ValueError("Create a new presenter only for a new narrated film")
            if self.audio is None:
                self.audio = "voice"
        if (self.refresh_visuals or self.refresh_audio) and not self.source_material:
            raise ValueError("Choose a source material before requesting revised visuals")
        if self.project_resolution == "inherit" and not self.source_material:
            raise ValueError("Choose a captured source material before inheriting its project")
        if self.clear_narration_words and (not self.source_material or self.narration_words is not None):
            raise ValueError("Clear an existing script limit or replace it, not both")
        if (self.project_resolution == "selected") != bool(self.project):
            raise ValueError(
                "Select one supplied creative-project alias or leave the project unresolved/standalone"
            )
        if self.narration_words and self.audio in {"silent", "music"}:
            raise ValueError("Spoken word limits require narration")
        return self


class StudioCall(Fields):
    instruction: str = Field(min_length=1, max_length=10000)
    title: str = Field(default="New material", min_length=1, max_length=160)
    references: list[Alias] = Field(default_factory=list, max_length=12)
    outcome_index: int | None = Field(default=None, ge=0, le=7, strict=True)
    presenter_reference: Alias | None = Field(default=None, exclude_if=lambda value: value is None)
    voice_reference: Alias | None = Field(default=None, exclude_if=lambda value: value is None)
    voice_language: Literal["en", "pl"] | None = Field(default=None, exclude_if=lambda value: value is None)
    voice_engine: Literal["fish_s2_pro", "chatterbox"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    presenter_quality: Literal["quality", "q4", "standard", "fast"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    presenter_placement: Literal["auto", "right", "bottom", "cutaways"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @property
    def speech_engine(self):
        return self.voice_engine or (
            "chatterbox" if self.voice_reference and self.voice_language == "pl" else "fish_s2_pro"
        )

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.references)) != len(self.references):
            raise ValueError("Choose each supplied media reference once")
        if self.voice_engine and not self.voice_reference:
            raise ValueError("Select the voice sample before its speech settings")
        if self.voice_engine == "chatterbox" and not self.voice_language:
            raise ValueError("Choose the language for Chatterbox")
        if (self.presenter_placement or self.presenter_quality) and not self.presenter_reference:
            raise ValueError("Choose the supplied presenter image before its placement")
        return self


def project_catalog(session, *, owner_id, location):
    # Do not even read private brand descriptions for an external provider.
    if location != "local":
        return {}
    rows = session.scalars(
        select(CreativeProject)
        .where(CreativeProject.owner_id == owner_id, CreativeProject.archived_at.is_(None))
        .order_by(CreativeProject.updated_at.desc(), CreativeProject.id.desc())
        .limit(MAX_PROJECTS)
    )
    result, used = {}, 2
    for row in rows:
        frozen = snapshot(session, row.id)
        public = {
            "name": frozen["name"],
            "aliases": [a[:100] for a in frozen["aliases"][:6]],
            "description": frozen["description"][:400],
            "language": frozen["identity"].get("language", "")[:80],
            "tone": frozen["identity"].get("tone", "")[:200],
            "defaults": frozen["defaults"],
        }
        alias = f"brand:{row.id}"
        cost = len(json.dumps({alias: public}, ensure_ascii=False).encode()) + 1
        if used + cost > CONTEXT_BYTES:
            break
        used += cost
        result[alias] = {"snapshot": frozen, "public": public}
    return result


def public_projects(catalog):
    return {alias: value["public"] for alias, value in catalog.items()}


def resolve_project_alias(project, catalog):
    """Bind a model-selected captured name/domain, never infer intent from words.

    The catalog advertises both opaque keys and human-facing project aliases.
    Exact unambiguous advertised labels denote that same frozen resource; no
    substring/fuzzy/domain discovery or new project authority is introduced.
    """
    if project in catalog:
        return project
    label = project.strip().casefold()
    matches = [
        alias
        for alias, entry in catalog.items()
        if label in {str(v).strip().casefold() for v in [entry["name"], *entry.get("aliases", [])]}
    ]
    if len(matches) != 1:
        raise ValueError(
            "Choose one unambiguous supplied creative-project alias; clarify an unknown or shared name"
        )
    return matches[0]


def selected_context(session, catalog, intent, *, source=None):
    """Only a server-captured alias selects a brand; overrides come from frozen intent."""
    if intent.project_resolution == "clarify":
        raise ValueError("Clarify the intended creative project before producing material")
    if intent.source_material and source is None:
        raise ValueError("The captured source material is missing")
    frozen = None
    if intent.project_resolution == "inherit":
        if source is None:
            raise ValueError("The captured source material is missing")
        _, revision, _ = source
        frozen = revision.project_snapshot or None
        if frozen:
            get_project(session, frozen["id"], active=True)
    if intent.project:
        entry = catalog.get(intent.project)
        if entry is None:
            raise ValueError("Choose a supplied creative-project alias")
        frozen = entry["snapshot"]
        # Recheck scope and archival authority; a historical identity snapshot
        # grants no permission to a removed, foreign or archived project.
        get_project(session, frozen["id"], active=True)
    base = (
        dict(source[1].options)
        if source is not None
        else dict(frozen["defaults"])
        if frozen
        else Defaults().model_dump()
    )
    return {
        "creative_project_id": frozen["id"] if frozen else None,
        "project_snapshot": deepcopy(frozen) if frozen else {},
        "options": intent_options(base, intent),
    }


def intent_options(base, intent):
    base = deepcopy(base)
    if intent.reference_film:
        base.update(format="film", aspect="landscape", audio="music")
    if intent.clear_narration_words:
        base.pop("narration_words", None)
    for key in ("format", "aspect", "audio", "duration_seconds"):
        if (value := getattr(intent, key)) is not None:
            base[key] = value
    if intent.narration_words is not None:
        base["narration_words"] = intent.narration_words.model_dump()
    return StudioOptions.model_validate(base).model_dump()


def reference_ids(session, *, owner_id, entries, aliases):
    """Uploaded/generated images and footage use existing exact owner-bound aliases."""
    if len(aliases) > 12 or len(set(aliases)) != len(aliases):
        raise ValueError("Choose up to twelve distinct supplied media references")
    result = []
    for alias in aliases:
        entry = entries.get(alias)
        if not entry or entry.get("type") not in {"image", "video"}:
            raise ValueError("Choose supplied image/video reference aliases")
        item = session.get(Artifact, entry["snapshot"]["id"])
        if item is None or item.owner_id != owner_id:
            raise ValueError("The reference owner changed")
        current = source_snapshot(session, item.id)
        expected = entry["snapshot"]
        if (
            current["sha256"] != expected["sha256"]
            or current["size_bytes"] != expected["size_bytes"]
            or current["relative_path"] != expected["relative_path"]
        ):
            raise ValueError("The supplied media reference changed")
        result.append(item.id)
    return result


def exhausted_studio_outcomes(observations):
    """Only server-recorded closed planning budgets, scoped to the current turn."""
    return {
        item["studio_outcome_index"]
        for item in observations
        if item.get("tool") == "studio.produce"
        and item.get("status") == "failed"
        and item.get("studio_attempt_exhausted") is True
        and type(item.get("studio_outcome_index")) is int
    }


def stopped_studio_outcomes(observations):
    """Return canonical Stop results for the current turn's Studio outcomes."""
    return {
        item["studio_outcome_index"]: item["studio_stop"]
        for item in observations
        if item.get("tool") == "studio.produce"
        and item.get("status") == "failed"
        and item.get("studio_stop")
        and type(item.get("studio_outcome_index")) is int
    }


def ready_studio_action(context):
    """Advance a fully bound film or subtitle request. Leave recovery to ReAct."""
    pending = context.get("missing_outcomes", [])
    if (
        len(pending) != 1
        or len(context.get("outcomes", [])) != 1
        or "studio.produce" not in context["tools"]
        or len(context["instruction"]) > 10000
    ):
        return None
    outcome = pending[0]
    studio = outcome.get("studio") or {}
    if (
        outcome["kind"] == "studio_material"
        and studio.get("reference_film")
        and not context.get("observations")
        and not outcome.get("studio_planning_exhausted")
    ):
        aliases = [studio["reference_film"]]
        if studio.get("brand_logo"):
            aliases.append(studio["brand_logo"])
        return dict(
            kind="tool",
            tool="studio.produce",
            arguments={
                "instruction": context["instruction"],
                "title": outcome["description"][:120],
                "outcome_index": 0,
                "references": [a for a in aliases if a not in context["sources"]],
            },
            reason="Inspect the reference, plan original shots and export the edited film",
        )
    if (
        outcome["kind"] == "studio_material"
        and (
            studio.get("diagram_revision")
            or (studio.get("subtitles_only") and studio.get("subtitle_language"))
        )
        and studio.get("source_material") in context.get("studio_materials", {})
        and not outcome.get("studio_planning_exhausted")
        and not context.get("observations")
        and not context.get("sources")
        and len(context["instruction"]) <= 8000
    ):
        return dict(
            kind="tool",
            tool="studio.produce",
            arguments={
                "instruction": context["instruction"],
                "title": outcome["description"][:120],
                "outcome_index": 0,
            },
            reason="Revise graphics while preserving the soundtrack"
            if studio.get("diagram_revision")
            else "Add a subtitle track to the completed Studio edit",
        )
    if (
        outcome["kind"] != "studio_material"
        or not studio.get("generated_presenter")
        or studio.get("project_resolution") != "standalone"
        or outcome.get("studio_planning_exhausted")
    ):
        return None
    aliases = outcome.get("source_inputs", [])
    if any(not a.startswith("input:source:") or a not in context["sources"] for a in aliases):
        return None
    if any(row["alias"].startswith("input:") for row in context.get("inputs_and_results", [])):
        return None
    observations = context["observations"]
    if aliases and not observations:
        if "web.read" in context["tools"] and context["remaining_tool_budget"] >= 2:
            return dict(
                kind="tool",
                tool="web.read",
                arguments={"sources": aliases},
                reason="Read the selected public sources for the film",
            )
        return None
    if aliases:
        if len(observations) != 1:
            return None
        read = observations[0]
        if (
            read["tool"] != "web.read"
            or read["status"] != "succeeded"
            or read["arguments"]["sources"] != aliases
        ):
            return None
    elif observations or context["sources"]:
        return None
    return dict(
        kind="tool",
        tool="studio.produce",
        arguments={
            "instruction": context["instruction"],
            "title": outcome["description"][:120],
            "outcome_index": 0,
        },
        reason="Create the presenter, narration and edited film from the brief",
    )


def bind_presenter_arguments(arguments, pending):
    """Collapse exact repeats of already frozen settings without adding authority."""
    index = arguments.get("outcome_index")
    matches = [
        o
        for o in pending
        if o["kind"] == "studio_material" and (index is None or index == o.get("outcome_index"))
    ]
    if len(matches) != 1 or arguments.get("presenter_reference"):
        return arguments
    host = (matches[0].get("studio") or {}).get("generated_presenter")
    if not host:
        return arguments
    bound = dict(arguments)
    for field in ("quality", "placement"):
        key = "presenter_" + field
        if key in bound and bound[key] == host.get(field):
            bound.pop(key)
    return bound
