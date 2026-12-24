"""Built-in productions. Discovery never grants permissions to execute a workflow."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Workflow:
    id: str
    entry: Literal["studio", "chat"]
    executor: str


@dataclass(frozen=True)
class Adaptation(Workflow):
    # These are persisted in existing Run snapshots. Keep the keys stable for recovery.
    flag: str
    value: str | bool
    tool: str

    def accepts(self, params):
        return (
            params.get(self.flag) == self.value
            and params.get("controller_provider", {}).get("location") == "local"
            and params.get("mcp_capabilities") is None
        )


SERIES = Workflow("documentary-series", "studio", "studio_episode")
REFERENCE = Adaptation(
    "reference-spot", "chat", "studio_reference", "controller_reference_policy", "film-v1", "studio.produce"
)
PODCAST = Adaptation(
    "podcast-retelling", "chat", "podcast_adaptation", "controller_podcast_adaptation", True, "podcast.adapt"
)
SHORT = Adaptation(
    "avatar-retelling", "chat", "avatar_adaptation", "controller_avatar_adaptation", True, "avatar.adapt"
)
WORKFLOWS = (SERIES, REFERENCE, PODCAST, SHORT)
# studio.produce also handles ordinary films. Only its reference binding needs REFERENCE.
DEDICATED_TOOLS = {item.tool: item for item in (PODCAST, SHORT)}


def snapshot_adaptations(body, counts, *, local: bool):
    """Freeze input eligibility at submission, independently of any UI shortcut."""
    if not local:
        return {}
    flags = {}
    video = body.source_video_id or body.web_search.enabled
    if video:
        flags[REFERENCE.flag] = REFERENCE.value
        if counts.get("image") and counts.get("audio"):
            flags[SHORT.flag] = SHORT.value
    if body.audio_artifact_id and (body.source_podcast_id or video):
        flags[PODCAST.flag] = PODCAST.value
    return flags
