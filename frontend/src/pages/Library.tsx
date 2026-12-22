import { FilmTrack, FilmDownloads } from "../components/media/FilmSubtitles";
import { artifactUrl } from "../lib/artifact-url";
import VoiceVolumeAction from "../components/media/VoiceVolumeAction";
import ArtifactThumbnail from "../components/media/ArtifactThumbnail";
import { copyText } from "../lib/clipboard";
import EditTimelineLink from "../components/media/EditTimelineLink";
import AddSoundLink from "../components/media/AddSoundLink";
import {
  Link,
  useParams,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import {
  useQuery,
  useMutation,
  useInfiniteQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useState, useRef, useEffect, useId, type KeyboardEvent } from "react";
import {
  Upload,
  Search,
  Trash2,
  AudioLines,
  Film,
  FileText,
  Image as ImageIcon,
} from "lucide-react";
import LibraryActions from "./LibraryActions";
import DataPreview from "./DataPreview";
import { api, type Artifact } from "../api";
import { ErrorNotice, Loading, PageTitle } from "../components/common";
import { Button } from "../components/ui/button";
import { time } from "../lib/utils";
import { useListKeyboard } from "./useListKeyboard";
import { ArtifactLineage } from "./ArtifactLineage";
import { artifactName } from "./artifactName";
import { PurgeActivity, PurgeButton } from "./LibraryPurge";
import {
  PromptReceipt,
  type TranslationReceipt,
} from "../components/media/PromptTranslation";

function positive(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value) && value > 0;
}

function durationLabel(value: number) {
  const seconds = Math.max(1, Math.round(value));
  const pad = (n: number) => String(n).padStart(2, "0");
  const mins = Math.floor(seconds / 60);
  return (
    (mins >= 60 ? Math.floor(mins / 60) + ":" + pad(mins % 60) : String(mins)) +
    ":" +
    pad(seconds % 60)
  );
}

function MediaPreview({ artifact }: { artifact: Artifact }) {
  const [measured, setMeasured] = useState(0);
  const { duration_seconds, frames, fps, samples, sample_rate } =
    artifact.metadata;
  const seconds = positive(duration_seconds)
    ? duration_seconds
    : positive(frames) && positive(fps)
      ? frames / fps
      : positive(samples) && positive(sample_rate)
        ? samples / sample_rate
        : measured;
  return (
    <>
      {artifact.type === "video" ? (
        <ArtifactThumbnail
          id={artifact.id}
          kind="video"
          onDuration={setMeasured}
        />
      ) : (
        <>
          <AudioLines size={34} aria-hidden="true" />
          {!positive(seconds) && (
            <ArtifactThumbnail
              id={artifact.id}
              kind="audio"
              onDuration={setMeasured}
            />
          )}
        </>
      )}
      {positive(seconds) && (
        <time
          className="artifact-duration"
          dateTime={`PT${Math.max(1, Math.round(seconds))}S`}
        >
          {durationLabel(seconds)}
        </time>
      )}
    </>
  );
}

export function ArtifactCards({
  artifacts,
  heading = "Artifacts",
  selected,
  onSelect,
}: {
  artifacts: Artifact[];
  heading?: string;
  selected?: Record<string, Artifact>;
  onSelect?: (artifact: Artifact, selected: boolean) => void;
}) {
  const headingId = useId();
  const labelId = useId();
  const navigate = useNavigate();
  const { listRef, index, onKeyDown, itemProps } = useListKeyboard(
    artifacts,
    (artifact) => artifact.id,
  );
  const handleKey = (event: KeyboardEvent<HTMLDivElement>) => {
    onKeyDown(event);
    if (event.key !== "Enter" || event.defaultPrevented) return;
    const target = event.target as HTMLElement;
    if (target.closest("a, button, textarea, input")) return;
    const selected = artifacts[index];
    if (selected?.id) {
      event.preventDefault();
      navigate(`/library/${selected.id}`);
    }
  };
  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId} className="sr-only">
        {heading}
      </h2>
      <p id={labelId} className="sr-only">
        Arrow keys choose an artifact while the grid is focused. Enter inspects
        it. Edit details, Trash and Restore stay on the selected artifact.
      </p>
      <div
        ref={listRef}
        className="artifact-grid"
        aria-labelledby={labelId}
        onKeyDown={handleKey}
      >
        {artifacts.map((a, i) => {
          const name = artifactName(a);
          const current = i === index;
          const shortId = a.id.slice(0, 8);
          return (
            <div
              className="artifact-card panel"
              key={a.id}
              {...itemProps(i, a.id)}
            >
              {onSelect && (
                <label className="library-select-artifact">
                  <input
                    type="checkbox"
                    checked={!!selected?.[a.id]}
                    disabled={!!a.purge_run_id || !!a.purged_at}
                    onChange={(event) => onSelect(a, event.target.checked)}
                    aria-label={`Select ${name} ${shortId}`}
                  />
                  Select
                </label>
              )}
              <Link
                className="artifact-card-inspect"
                to={`/library/${a.id}`}
                tabIndex={current ? 0 : -1}
                aria-label={`Inspect ${name} ${shortId}`}
              >
                {a.purged_at || a.purge_run_id ? (
                  <div className="artifact-placeholder">
                    <FileText size={30} />
                    <span>{a.purged_at ? "Deleted" : "Deleting"}</span>
                  </div>
                ) : a.type === "image" ? (
                  <ArtifactThumbnail id={a.id} kind="image" />
                ) : (
                  <div
                    className={`artifact-placeholder artifact-kind-${a.type}`}
                  >
                    {a.type === "video" || a.type === "audio" ? (
                      <MediaPreview artifact={a} />
                    ) : (
                      <FileText size={30} aria-hidden="true" />
                    )}
                    <span className="artifact-kind-label">
                      {a.type === "video" ? (
                        <Film size={12} aria-hidden="true" />
                      ) : a.type === "audio" ? (
                        <AudioLines size={12} aria-hidden="true" />
                      ) : null}
                      {a.type.replaceAll("_", " ")}
                    </span>
                  </div>
                )}
                <div>
                  {a.metadata.library_role === "final" && (
                    <small className="artifact-final">Final</small>
                  )}
                  <strong>{name}</strong>
                  <span>
                    {a.metadata.backend ?? a.type}
                    {a.metadata.width
                      ? ` · ${a.metadata.width} × ${a.metadata.height}`
                      : ""}
                  </span>
                  <small>{time(a.created_at)}</small>
                  {editReviewLabel(a) && <small>{editReviewLabel(a)}</small>}
                </div>
              </Link>
              <LibraryActions artifact={a} tabIndex={current ? 0 : -1} />
            </div>
          );
        })}
      </div>
    </section>
  );
}

export function Library() {
  const [kind, setKind] = useState("media");
  const [params, setParams] = useSearchParams();
  const requested = params.get("view");
  const view =
    requested === "final" || requested === "working" || requested === "trash"
      ? requested
      : "active";
  function setView(next: string) {
    setSelected({});
    setParams(next === "active" ? {} : { view: next });
  }
  const [search, setSearch] = useState("");
  const [term, setTerm] = useState("");
  const [dragging, setDragging] = useState(false);
  const [selected, setSelected] = useState<Record<string, Artifact>>({});
  const input = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const cache = useQueryClient();
  const trashCount = useQuery({
    queryKey: ["library-trash-count"],
    queryFn: () => api<{ count: number }>("/library/trash-count"),
    enabled: view === "trash",
  });
  useEffect(() => {
    const timer = setTimeout(() => setTerm(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);
  const query = useInfiniteQuery({
    queryKey: ["library", kind, view, term],
    initialPageParam: 0,
    queryFn: ({ pageParam }) =>
      api<Artifact[]>(
        `/artifacts?${new URLSearchParams({ kind, view, search: term, limit: "50", offset: String(pageParam) })}`,
      ),
    getNextPageParam: (last, pages) =>
      last.length === 50 ? pages.length * 50 : undefined,
  });
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const audio =
        /\.wav$/i.test(file.name) ||
        ["audio/wav", "audio/x-wav"].includes(file.type);
      const dataFile = /\.(csv|xlsx|json)$/i.test(file.name);
      if (!audio && !dataFile && !/\.(png|jpe?g|webp)$/i.test(file.name))
        throw new Error(
          "Import PNG, JPEG, WebP, PCM WAV, CSV, XLSX or JSON files.",
        );
      const body = new FormData();
      body.append("file", file);
      return api<Artifact>(
        dataFile
          ? "/data/uploads"
          : audio
            ? "/audio/uploads"
            : "/images/uploads",
        {
          method: "POST",
          body,
        },
      );
    },
    onSuccess: (artifact) => {
      void cache.invalidateQueries({ queryKey: ["library"] });
      navigate(`/library/${artifact.id}`);
    },
  });
  const artifacts = query.data?.pages.flat() ?? [];
  return (
    <>
      <PageTitle
        eyebrow="COLLECTION / LIBRARY"
        title={
          view === "trash"
            ? "Your Library trash."
            : "Everything you create, in one place."
        }
        action={
          <>
            <input
              ref={input}
              hidden
              type="file"
              accept="image/png,image/jpeg,image/webp,audio/wav,.wav,.csv,.xlsx,.json"
              aria-label="Import artifact"
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) upload.mutate(file);
              }}
            />
            <Button
              disabled={upload.isPending}
              onClick={() => input.current?.click()}
            >
              <Upload size={16} />
              {upload.isPending ? "Importing…" : "Import file"}
            </Button>
          </>
        }
      >
        {" "}
        {view === "trash"
          ? "Restore files you still need, or permanently delete them to free storage. History stays available."
          : "Images, voices, videos and working files — with their source and history intact."}
      </PageTitle>
      <PurgeActivity />
      <div className="library-toolbar">
        <div
          className="library-type-tabs"
          role="group"
          aria-label="Artifact type"
        >
          {[
            ["media", "Media"],
            ["", "All"],
            ["image", "Images"],
            ["audio", "Audio"],
            ["video", "Video"],
            ["files", "Files"],
          ].map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={kind === value}
              onClick={() => setKind(value)}
            >
              {label}
            </button>
          ))}
        </div>
        {view !== "trash" && (
          <div
            className="library-type-tabs library-views"
            role="group"
            aria-label="Collection"
          >
            {[
              ["active", "Library"],
              ["final", "Final"],
              ["working", "Working files"],
            ].map(([value, label]) => (
              <button
                type="button"
                key={value}
                aria-pressed={view === value}
                onClick={() => setView(value)}
              >
                {label}
              </button>
            ))}
          </div>
        )}
        <button
          type="button"
          className={`library-trash-toggle ${view === "trash" ? "is-active" : ""}`}
          aria-pressed={view === "trash"}
          onClick={() => setView(view === "trash" ? "active" : "trash")}
        >
          <Trash2 size={15} />
          {view === "trash" ? "Back to Library" : "Trash"}
        </button>
        {view === "trash" && (
          <PurgeButton
            emptyTrash
            count={trashCount.data?.count}
            onConfirmed={() => setSelected({})}
          />
        )}
      </div>
      {(artifacts.length > 0 || Object.keys(selected).length > 0) && (
        <div className="library-selection-toolbar">
          <label>
            <input
              type="checkbox"
              aria-label="Select all loaded artifacts"
              checked={
                artifacts.filter((a) => !a.purge_run_id).length > 0 &&
                artifacts
                  .filter((a) => !a.purge_run_id)
                  .every((a) => !!selected[a.id])
              }
              onChange={(event) => {
                const checked = event.target.checked;
                setSelected((old) => {
                  const next = { ...old };
                  artifacts
                    .filter((a) => !a.purge_run_id)
                    .forEach((a) => {
                      if (checked) next[a.id] = a;
                      else delete next[a.id];
                    });
                  return next;
                });
              }}
            />
            Select loaded
          </label>
          {Object.keys(selected).length > 0 && (
            <>
              <span>
                {Object.keys(selected).length} selected across filters
              </span>
              <Button variant="ghost" onClick={() => setSelected({})}>
                Clear selection
              </Button>
              <PurgeButton
                artifacts={Object.values(selected)}
                onConfirmed={() => setSelected({})}
              />
            </>
          )}
        </div>
      )}
      <div className="library-search-row">
        <label>
          <Search size={16} />
          <span className="sr-only">Search Library</span>
          <input
            placeholder="Search names and notes…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <span>
          {artifacts.length} {query.hasNextPage ? "shown" : "artifacts"}
          {query.isFetching && !query.isFetchingNextPage ? " · updating" : ""}
        </span>
      </div>
      <ErrorNotice error={query.error ?? upload.error} />
      <div
        className={`library-drop-area ${dragging ? "is-dragging" : ""}`}
        onDragOver={(event) => {
          event.preventDefault();
          if (!upload.isPending) setDragging(true);
        }}
        onDragLeave={(event) => {
          if (
            !(event.relatedTarget instanceof Node) ||
            !event.currentTarget.contains(event.relatedTarget)
          )
            setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          const file = event.dataTransfer.files[0];
          if (file && !upload.isPending) upload.mutate(file);
        }}
      >
        {dragging && (
          <div className="library-drop-overlay">
            <Upload size={30} />
            Drop a file to add it to Library
          </div>
        )}
        {query.isPending ? (
          <Loading />
        ) : artifacts.length ? (
          <ArtifactCards
            artifacts={artifacts}
            heading="Library"
            selected={selected}
            onSelect={(artifact, checked) =>
              setSelected((old) => {
                const next = { ...old };
                if (checked) next[artifact.id] = artifact;
                else delete next[artifact.id];
                return next;
              })
            }
          />
        ) : (
          <section className="panel library-empty">
            <ImageIcon size={36} />
            <h2>
              {term
                ? "No matching artifacts"
                : view === "trash"
                  ? "Your trash is empty"
                  : view === "final"
                    ? "No final versions yet"
                    : view === "working"
                      ? "No working files here"
                      : "Make room for your next idea."}
            </h2>
            <p>
              {term
                ? "Try another name, note or type filter."
                : view === "trash"
                  ? "Artifacts you move to Trash will appear here."
                  : view === "final" || view === "working"
                    ? "Choose Edit details on a file to change its collection, or try a different type filter."
                    : "Drop an image, WAV, CSV, XLSX or JSON here, or import a file."}
            </p>
            {view === "active" && !term && (
              <div>
                <Button asChild variant="secondary">
                  <Link to="/images">Create an image</Link>
                </Button>
                <Button asChild variant="ghost">
                  <Link to="/audio">Create speech</Link>
                </Button>
              </div>
            )}
          </section>
        )}
      </div>
      {query.hasNextPage && (
        <div className="library-load-more">
          <Button
            variant="secondary"
            disabled={query.isFetchingNextPage}
            onClick={() => void query.fetchNextPage()}
          >
            {query.isFetchingNextPage ? "Loading…" : "Load more artifacts"}
          </Button>
        </div>
      )}
    </>
  );
}
export function ArtifactDetail() {
  const { id } = useParams();
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<Error | null>(null);
  const query = useQuery({
    queryKey: ["artifact", id],
    queryFn: () => api<Artifact>(`/artifacts/${id}`),
  });
  const a = query.data;
  const translation = a?.metadata.prompt_translation as
    TranslationReceipt | undefined;
  const translations = (a?.metadata.prompt_translations ??
    []) as TranslationReceipt[];
  const prompt =
    translation?.original.edit_prompt ||
    translation?.original.prompt ||
    translation?.original.caption ||
    a?.metadata.edit_prompt ||
    a?.metadata.prompt ||
    a?.metadata.text ||
    "";
  return (
    <>
      <Link className="back-link" to="/library">
        ← Library
      </Link>
      <PageTitle
        eyebrow="COLLECTION / INSPECTOR"
        title={a?.title || a?.original_filename || "Artifact"}
        action={a && <LibraryActions artifact={a} />}
      >
        Sources, derived artifacts, parameters, and execution history.
      </PageTitle>
      <ErrorNotice error={query.error ?? copyError} />
      {id && <PurgeActivity artifactId={id} />}
      {a?.trashed_at && !a.purge_run_id && !a.purged_at && (
        <div className="notice">
          <Trash2 size={16} />
          This artifact is in Trash. Restore it above to return it to Library.
        </div>
      )}
      {query.isPending ? (
        <Loading />
      ) : (
        a && (
          <div className="image-workspace">
            <section className="panel artifact-preview">
              <VoiceVolumeAction key={a.id} artifact={a} />
              {a.purged_at || a.purge_run_id ? (
                <div className="library-deleted-placeholder">
                  <Trash2 size={38} />
                  <h2>
                    {a.purged_at
                      ? "Artifact permanently deleted"
                      : "Permanent deletion started"}
                  </h2>
                  <p>
                    File playback, download and reuse are unavailable. Its
                    sources, parameters and execution history remain below.
                  </p>
                  {a.purge_run_id && (
                    <Link to={`/runs/${a.purge_run_id}`}>Inspect deletion</Link>
                  )}
                </div>
              ) : (
                <>
                  {a.metadata.data_input === true && (
                    <DataPreview artifact={a} />
                  )}
                  {a.type === "image" && (
                    <img
                      src={artifactUrl(a.id, "file")}
                      alt={prompt || a.original_filename}
                    />
                  )}
                  {a.type === "video" && (
                    <video
                      controls
                      preload="metadata"
                      src={artifactUrl(a.id, "file")}
                      aria-label="Generated video"
                      style={{ maxWidth: "100%" }}
                    >
                      <FilmTrack film={a} />
                    </video>
                  )}
                  {a.type === "audio" && (
                    <audio
                      controls
                      preload="metadata"
                      src={artifactUrl(a.id, "file")}
                      aria-label="Generated audio"
                    />
                  )}
                  <FilmDownloads film={a} />
                  <a
                    href={artifactUrl(a.id, "file")}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open full artifact ↗
                  </a>
                </>
              )}
            </section>
            <aside className="panel content-panel">
              <h2>Artifact details</h2>
              {editReviewLabel(a) && (
                <p className="notice">{editReviewLabel(a)}</p>
              )}
              {a.notes && (
                <div className="library-notes">
                  <h3>Your notes</h3>
                  <p>{a.notes}</p>
                </div>
              )}
              <p>
                {a.metadata.width
                  ? `${a.metadata.width} × ${a.metadata.height} · `
                  : ""}
                {(a.size_bytes / 1024).toFixed(0)} KiB
              </p>
              <p className="muted">{time(a.created_at)}</p>
              <AddSoundLink artifact={a} />
              <EditTimelineLink artifact={a} />
              {!a.purged_at && !a.purge_run_id && a.type === "image" && (
                <div className="artifact-actions">
                  {[
                    ["img2img", "Edit"],
                    ["upscale", "Upscale"],
                  ].map(([mode, label]) => (
                    <Button key={mode} asChild variant="secondary">
                      <Link to={`/images?mode=${mode}&input=${a.id}`}>
                        {label}
                      </Link>
                    </Button>
                  ))}
                  <Button asChild variant="secondary">
                    <Link to={`/video?input=${a.id}`}>Animate image</Link>
                  </Button>
                  <Button asChild variant="secondary">
                    <Link
                      to={`/avatars?image=${a.id}`}
                      aria-label={`Use as portrait ${a.id.slice(0, 8)}`}
                    >
                      Use as portrait
                    </Link>
                  </Button>
                </div>
              )}
              {!a.purged_at &&
                !a.purge_run_id &&
                a.type === "audio" &&
                a.metadata?.capability !== "audio.effects" && (
                  <div className="artifact-actions">
                    <Button asChild variant="secondary">
                      <Link to={`/audio?input=${a.id}`}>
                        Use as voice reference
                      </Link>
                    </Button>
                    <Button asChild variant="secondary">
                      <Link
                        to={`/avatars?audio=${a.id}`}
                        aria-label={`Use as speech ${a.id.slice(0, 8)}`}
                      >
                        Use as speech
                      </Link>
                    </Button>
                  </div>
                )}
              {prompt && (
                <>
                  <h3>
                    {a.metadata?.capability === "audio.effects"
                      ? "Sound description"
                      : a.type === "audio"
                        ? "Spoken text"
                        : "Prompt"}
                  </h3>
                  <p className="prompt-text">{prompt}</p>
                  <Button
                    variant="ghost"
                    onClick={() => {
                      void copyText(prompt)
                        .then(() => {
                          setCopied(true);
                          setCopyError(null);
                        })
                        .catch(() =>
                          setCopyError(
                            new Error(
                              "Clipboard unavailable. Select and copy the prompt text.",
                            ),
                          ),
                        );
                    }}
                  >
                    {copied
                      ? "Copied"
                      : a.type === "audio"
                        ? "Copy text"
                        : "Copy prompt"}
                  </Button>
                </>
              )}
              {translation && <PromptReceipt receipt={translation} />}
              {translations.map((item, index) => (
                <PromptReceipt key={index} receipt={item} />
              ))}
              {a.run_id && (
                <p>
                  <Link to={`/runs/${a.run_id}`}>Inspect source run →</Link>
                </p>
              )}
              {id && <ArtifactLineage artifactId={id} />}
              <details>
                <summary>All parameters</summary>
                <pre>{JSON.stringify(a.metadata, null, 2)}</pre>
              </details>
            </aside>
          </div>
        )
      )}
    </>
  );
}

function editReviewLabel(artifact: Artifact): string | null {
  const review = artifact.metadata.image_edit_review as
    { status?: string } | undefined;
  if (review?.status === "pending")
    return "Edit attempt · awaiting verification";
  if (review?.status === "rejected")
    return "Edit attempt · changes not verified";
  if (review?.status === "accepted") return "Edit · changes verified";
  return null;
}
