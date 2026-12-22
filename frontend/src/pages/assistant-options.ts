import type { AssistantOptions } from "./AssistantActions";

export const emptyOptions: AssistantOptions = {
  action: "auto",
  image_artifact_ids: [],
  audio_artifact_id: null,
  coding: null,
  new_project: null,
  commit: null,
  publish: null,
  load: null,
  stop: null,
};

export function acceptsLocalAttachments(options: AssistantOptions) {
  return (
    ["auto", "chat"].includes(options.action) &&
    !options.image_artifact_ids.length &&
    !options.audio_artifact_id &&
    !options.source_video_id &&
    !options.source_podcast_id &&
    !options.data &&
    !options.github &&
    !options.coding &&
    !options.new_project &&
    !options.commit &&
    !options.publish &&
    !options.load &&
    !options.stop &&
    !options.music &&
    !options.effects &&
    !options.media &&
    !options.upscale_result &&
    !options.speech_text &&
    !options.speech_model_id &&
    !options.avatar_model_id
  );
}

export function effectsScopeReady(
  options: Pick<AssistantOptions, "action" | "effects">,
) {
  if (options.action === "audio.effects")
    return !!options.effects?.video_artifact_id;
  if (options.action === "video.generate" && options.effects)
    return !!options.effects.prompt?.trim();
  return true;
}

export function mediaWebAllowed(options: AssistantOptions, draft: string) {
  if (options.source_video_id || options.source_podcast_id) return false;
  if (!options.audio_artifact_id && !options.image_artifact_ids.length)
    return true;
  return options.action === "auto" && /https?:\/\//i.test(draft);
}
