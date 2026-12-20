import { FilmTrack, FilmDownloads } from "../components/media/FilmSubtitles";
import { artifactUrl } from "../lib/artifact-url";
import { useId, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { SourceCards } from "./ChatWebSearch";
import { Globe, ChevronDown } from "lucide-react";
import type { Artifact } from "../api";
import { Button } from "../components/ui/button";
import type { ActionResult, AssistantOptions } from "./AssistantActions";

const TERMINAL = new Set(["succeeded", "failed", "canceled", "interrupted"]);
const SOURCE_TOOLS = new Set([
  "web.search",
  "web.read",
  "web.image_search",
  "web.image_import",
  "artifact.read",
  "image.describe",
  "chat.reply",
  "system.inspect",
]);

function deliverables(result: ActionResult) {
  const seen = new Set<string>();
  return (result.controller_steps ?? [])
    .filter(
      (step) => step.status === "succeeded" && !SOURCE_TOOLS.has(step.tool),
    )
    .flatMap((step) =>
      (step.result.artifacts ?? []).map((artifact) => ({
        artifact,
        studio: step.result.studio_material_id
          ? {
              id: step.result.studio_material_id,
              revision: step.result.studio_revision_id,
            }
          : null,
      })),
    )
    .filter(({ artifact }) => {
      if (
        seen.has(artifact.id) ||
        artifact.trashed_at ||
        artifact.purged_at ||
        artifact.purge_run_id ||
        artifact.type === "log" ||
        artifact.metadata?.reference_only === true ||
        artifact.metadata?.internal_media === true ||
        artifact.metadata?.song_preparation === true ||
        artifact.metadata?.operation === "image.describe" ||
        ["pending", "rejected"].includes(
          String(
            (artifact.metadata?.image_edit_review as { status?: string })
              ?.status,
          ),
        )
      )
        return false;
      seen.add(artifact.id);
      return true;
    });
}

export default function ControllerResults({
  result,
  children,
  inputs,
  busy,
  onUse,
  active,
  drafts,
}: {
  result: ActionResult;
  children: (deliveredIds: ReadonlySet<string>) => ReactNode;
  inputs?: AssistantOptions;
  busy?: boolean;
  onUse?: (artifact: Artifact) => void;
  active: boolean;
  drafts?: ReactNode;
}) {
  const steps = result.controller_steps ?? [];
  const finished = result.task_status
    ? TERMINAL.has(result.task_status)
    : steps.every((step) => TERMINAL.has(step.status));
  const [choice, setChoice] = useState<{
    finished: boolean;
    expanded: boolean;
  } | null>(null);
  const expanded = choice?.finished === finished ? choice.expanded : !finished;
  const id = useId();
  const artifacts = deliverables(result);
  const links = new Map<string, (typeof steps)[number]["sources"][number]>();
  const searches = steps.filter(
    (step) =>
      step.status === "succeeded" &&
      ["web.search", "web.read", "web.image_search"].includes(step.tool),
  );
  for (const step of searches)
    for (const source of step.sources) {
      if (!links.has(source.url)) links.set(source.url, source);
    }
  const sources = [...links.values()].sort(
    (a, b) => Number(!!b.passage) - Number(!!a.passage),
  );
  const queries = [
    ...new Set(
      searches.flatMap((step) => (step.search ? [step.search.query] : [])),
    ),
  ];
  const pendingSearch = steps.find(
    (step) => step.search && !TERMINAL.has(step.status),
  );
  const unavailable = searches.find((step) => step.search?.unavailable)?.search
    ?.unavailable;
  const partial = searches.some((step) => step.search?.partial);

  return (
    <>
      {!finished &&
        steps.map((step) => {
          const progress = step.result.podcast_progress;
          if (step.status !== "running" || !progress) return null;
          const label = {
            extract: "Preparing podcast audio",
            transcribe: "Transcribing sections",
            rewrite: "Rewriting and reviewing sections",
            narrate: "Recording narration",
          }[progress.stage];
          return (
            <div className="row" role="status" key={step.run_id}>
              <span>{label}</span>
              <progress
                aria-label={label}
                value={progress.done}
                max={progress.total}
              />
              {progress.total !== undefined && (
                <span>
                  {progress.done} of {progress.total} complete
                </span>
              )}
            </div>
          );
        })}
      {artifacts.length > 0 && (
        <section
          className="controller-deliverables"
          aria-label="Generated results"
        >
          {artifacts.map(({ artifact, studio }, index) => (
            <figure key={artifact.id}>
              {artifact.type === "image" && (
                <a
                  href={artifactUrl(artifact.id, "file")}
                  target="_blank"
                  rel="noreferrer"
                  aria-label={`Open ${artifact.title || `image ${index + 1}`} in full size`}
                  tabIndex={active ? 0 : -1}
                >
                  <img
                    src={artifactUrl(artifact.id, "file")}
                    alt={artifact.title || `Generated image ${index + 1}`}
                    loading="lazy"
                  />
                </a>
              )}
              {artifact.type === "video" && (
                <video
                  controls
                  preload="metadata"
                  src={artifactUrl(artifact.id, "file")}
                  aria-label={
                    studio ? "Generated Studio film" : "Generated avatar video"
                  }
                  tabIndex={active ? 0 : -1}
                >
                  <FilmTrack film={artifact} />
                </video>
              )}
              {artifact.type === "audio" && (
                <audio
                  controls
                  preload="metadata"
                  src={artifactUrl(artifact.id, "file")}
                  aria-label={
                    artifact.metadata?.operation === "podcast.adapt"
                      ? "Generated podcast"
                      : artifact.metadata?.capability === "audio.music"
                        ? "Generated music"
                        : "Generated speech"
                  }
                  tabIndex={active ? 0 : -1}
                />
              )}
              <figcaption>
                <Link to={`/library/${artifact.id}`} tabIndex={active ? 0 : -1}>
                  {artifact.title ||
                    `${artifact.type.charAt(0).toUpperCase()}${artifact.type.slice(1)} ${index + 1}`}
                </Link>
                <FilmDownloads film={artifact} active={active} />
                {artifact.type === "audio" &&
                  artifact.metadata?.operation === "podcast.adapt" && (
                    <a
                      href={artifactUrl(artifact.id, "file")}
                      download="podcast.mp3"
                      tabIndex={active ? 0 : -1}
                    >
                      Download MP3
                    </a>
                  )}
                {studio && (
                  <Link
                    to={`/studio/materials/${studio.id}${studio.revision ? `?revision=${encodeURIComponent(studio.revision)}` : ""}`}
                    tabIndex={active ? 0 : -1}
                  >
                    Open in Studio
                  </Link>
                )}
                {artifact.type === "audio" &&
                  artifact.metadata?.capability === "audio.music" &&
                  typeof artifact.metadata.lyrics === "string" &&
                  artifact.metadata.lyrics.trim() && (
                    <details>
                      <summary>Song lyrics</summary>
                      <p className="controller-result-lyrics">
                        {artifact.metadata.lyrics}
                      </p>
                    </details>
                  )}
                {onUse &&
                  (artifact.type === "image" ||
                    (artifact.type === "audio" &&
                      artifact.mime_type === "audio/wav" &&
                      artifact.metadata?.capability !== "audio.music")) && (
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={
                        !active ||
                        busy ||
                        inputs?.image_artifact_ids.includes(artifact.id) ||
                        inputs?.audio_artifact_id === artifact.id ||
                        (artifact.type === "image" &&
                          (inputs?.image_artifact_ids.length ?? 0) >=
                            (inputs?.action === "image.describe" ? 4 : 8))
                      }
                      onClick={() => onUse(artifact)}
                    >
                      {inputs?.image_artifact_ids.includes(artifact.id) ||
                      inputs?.audio_artifact_id === artifact.id
                        ? "Added to next message"
                        : artifact.type === "image"
                          ? "Use as image reference"
                          : "Use as voice reference"}
                    </Button>
                  )}
              </figcaption>
            </figure>
          ))}
        </section>
      )}
      {pendingSearch?.search && (
        <div className="search-progress" role="status">
          <Globe size={16} aria-hidden="true" />
          <span>Searching the web</span>
          <strong>{pendingSearch.search.query}</strong>
        </div>
      )}
      {!finished &&
        !pendingSearch &&
        steps.at(-1)?.search &&
        sources.length > 0 && (
          <div className="search-progress" role="status">
            <Globe size={16} aria-hidden="true" />
            <span>Reviewing search results</span>
          </div>
        )}
      {(sources.length > 0 || queries.length > 0) && (
        <section className="chat-public-sources" aria-label="Web sources">
          <h3>
            <Globe size={15} aria-hidden="true" />
            Sources <span>{sources.length}</span>
            {queries.length > 0 && (
              <small title={queries.join(" · ")}>{queries.join(" · ")}</small>
            )}
          </h3>
          {sources.length > 0 ? (
            <SourceCards items={sources} active={active} />
          ) : unavailable ? (
            <p className="muted">
              {unavailable === "refresh"
                ? "Refresh Localune to use web search."
                : "Search service unavailable. Try again or share a link."}
            </p>
          ) : (
            <p className="muted">
              No matching pages found. Try a more specific name or include a
              public website.
            </p>
          )}
          {partial && !unavailable && !sources.length && (
            <p className="muted">Some engines returned incomplete results.</p>
          )}
        </section>
      )}
      {drafts}
      <section className="controller-activity" aria-label="Task activity">
        <button
          type="button"
          className="controller-activity-heading"
          aria-expanded={expanded}
          aria-controls={id}
          tabIndex={active ? 0 : -1}
          onClick={() => setChoice({ finished, expanded: !expanded })}
        >
          <ChevronDown aria-hidden="true" size={16} />
          <span>Task activity</span>
          <span className="controller-activity-count">
            {steps.length} {steps.length === 1 ? "step" : "steps"}
          </span>
        </button>
        {expanded && (
          <div id={id}>
            {children(new Set(artifacts.map(({ artifact }) => artifact.id)))}
          </div>
        )}
      </section>
    </>
  );
}
