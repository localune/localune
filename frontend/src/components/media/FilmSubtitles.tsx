import type { Artifact } from "../../api";
import { artifactUrl } from "../../lib/artifact-url";

function subtitles(artifact: Artifact) {
  const meta = artifact.metadata;
  if (
    meta?.capability !== "studio.subtitles" ||
    typeof meta.subtitle_language !== "string"
  )
    return null;
  function url(id: unknown) {
    return typeof id === "string" && /^[a-f0-9-]{36}$/i.test(id)
      ? artifactUrl(id, "file")
      : null;
  }
  return {
    language: meta.subtitle_language,
    captions: url(meta.vtt_id),
    srt: url(meta.srt_id),
    clean: url(meta.clean_video_id),
  };
}

export function FilmTrack({ film }: { film: Artifact }) {
  const track = subtitles(film);
  return track?.captions ? (
    <track
      key={track.captions}
      kind="subtitles"
      srcLang={track.language}
      label={track.language.toUpperCase()}
      src={track.captions}
      default
    />
  ) : null;
}

export function FilmDownloads({
  film,
  active = true,
}: {
  film: Artifact;
  active?: boolean;
}) {
  const track = subtitles(film);
  if (!track) return null;
  return (
    <span className="flex flex-wrap gap-3 text-sm">
      {track.clean && (
        <a href={track.clean} tabIndex={active ? 0 : -1} download>
          Without subtitles
        </a>
      )}
      {track.srt && (
        <a href={track.srt} tabIndex={active ? 0 : -1} download>
          Subtitles · {track.language.toUpperCase()} (SRT)
        </a>
      )}
      {track.captions && (
        <a href={track.captions} tabIndex={active ? 0 : -1} download>
          WebVTT
        </a>
      )}
    </span>
  );
}
