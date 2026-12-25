import { useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Radio } from "lucide-react";
import { useAccount } from "../account-context";
import { api } from "../api";
import { ErrorNotice } from "../components/common";
import { creativeJson } from "../components/creative/creative-project";
import MediaInput from "../components/media/MediaInput";
import { Button } from "../components/ui/button";
import { artifactUrl } from "../lib/artifact-url";
import { randomId } from "../lib/random-id";
import UnifiedModelPicker, { type Catalog } from "./UnifiedModelPicker";
import "./StudioEpisodes.css";

const endpoint = "/studio/episodes";
const local = "local-openai-compatible";
const initial = {
  channel: "",
  public_topic: "",
  remit:
    "Find a surprising true story behind a rising topic. Explain what happened, how we know and what remains uncertain.",
  minutes: 12,
  shorts: 2,
  voice: "male",
  model: "",
  motion: true,
  archive: true,
  archive_groups: false,
  portrait: null as string | null,
  art: "",
  music: "",
};
type Settings = typeof initial;
type Episode = {
  id: string;
  settings: Settings;
  schedule?: { next?: string; every_days?: number; reason?: string };
  status: string;
  title: string | null;
  error: string;
  stage: string;
  archive_found?: number;
  archive_reused?: number;
  archive_seconds?: number;
  archive_checked?: number;
  archive_used?: number;
  thumbnail?: string | null;
  thumbnail_pending?: boolean;
  signal?: {
    title: string;
    feed: string;
    date: string;
    views?: number;
    week_earlier?: number;
    interest?: string;
  };
  sources?: { id: number; url: string; title: string; publisher: string }[];
  parts?: {
    title: string;
    vertical: boolean;
    words: number;
    seconds: number | null;
  }[];
  written: number;
  done: number;
  outputs: string[];
  created_at: string;
};
function active(row: Episode) {
  return !["failed", "succeeded", "interrupted", "canceled"].includes(
    row.status,
  );
}
function progress(row: Episode) {
  const total = Math.ceil(row.settings.minutes / 3) + row.settings.shorts;
  if (!active(row))
    return row.status === "succeeded" ? "Ready for review" : row.status;
  const descriptions: Record<string, string> = {
    queued: "Waiting for the local editor",
    trends: "Comparing current headlines and public interest",
    research: "Reading sources and checking the central claim",
    outline: "Writing the opening",
    written:
      "Checking the script · " + row.written + " of " + total + " written",
    revision: "Revising the script",
    archive:
      "Finding archive footage · " + (row.archive_found ?? 0) + " selected",
    inspecting: "Checking footage against narration on this computer",
    directed: "Preparing the edit",
    producing: "Rendering · " + row.done + " of " + total + " cuts complete",
    assembling: "Editing pictures and captions",
  };
  return descriptions[row.stage] ?? "Preparing the editor";
}

export default function StudioEpisodes() {
  const { user } = useAccount();
  const cache = useQueryClient();
  const key = ["studio-episodes", user?.id];
  const [draft, setDraft] = useState<Settings | null>(null);
  const [playing, setPlaying] = useState("");
  const history = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api<Episode[]>(endpoint, { signal }),
    refetchInterval: (query) =>
      query.state.data?.some((r) => active(r) || r.thumbnail_pending)
        ? 8000
        : false,
  });
  const stop = useMutation({
    mutationFn: (id: string) =>
      api(endpoint + "/" + id + "/stop", creativeJson("POST", {})),
    onSuccess: () => cache.invalidateQueries({ queryKey: key }),
  });
  const cover = useMutation({
    mutationFn: (id: string) =>
      api(endpoint + "/" + id + "/thumbnail", creativeJson("POST", {})),
    onSuccess: () => cache.invalidateQueries({ queryKey: key }),
  });
  const schedule = useMutation({
    mutationFn: ({ id, days }: { id: string; days: number }) =>
      api(endpoint + "/" + id + "/schedule", {
        ...creativeJson("PUT", {
          every_days: days,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          hour: 21,
        }),
      }),
    onSuccess: () => cache.invalidateQueries({ queryKey: key }),
  });
  const rows = history.data ?? [];
  return (
    <section className="episode-desk">
      <div className="episode-body">
        <div className="episode-heading">
          <p>
            Choose an editorial direction. Localune looks for a story in current
            feeds, reads public sources and writes an English documentary with
            separate short scripts. Vertical cuts include permanent captions
            with word highlights for silent playback. The full film comes with a
            YouTube thumbnail.
          </p>
          {!draft && (
            <Button onClick={() => setDraft(initial)}>New episode</Button>
          )}
        </div>
        <ErrorNotice
          error={history.error ?? stop.error ?? cover.error ?? schedule.error}
        />
        {draft && (
          <EpisodeForm
            start={draft}
            close={() => setDraft(null)}
            onCreated={async () => {
              setDraft(null);
              await cache.invalidateQueries({ queryKey: key });
            }}
          />
        )}
        {rows.map((row) => (
          <article key={row.id} className="episode-row">
            <div>
              <small>
                {row.settings.channel} ·{" "}
                {new Date(row.created_at).toLocaleDateString()}
              </small>
              <h3>{row.title || "Finding a story"}</h3>
              <span role="status">{progress(row)}</span>
              {row.settings.archive && row.archive_used != null && (
                <p>
                  {row.archive_used} archive inserts
                  {row.archive_seconds != null &&
                    ` · ${row.archive_seconds}s on screen across all cuts`}
                  . {row.archive_checked ?? 0} candidates checked
                  {row.archive_reused
                    ? `, including ${row.archive_reused} from your Library`
                    : ""}
                  . Review source credits and rights before sharing.
                </p>
              )}
              {row.error && <p role="alert">{row.error}</p>}
            </div>
            <div className="episode-actions">
              {active(row) ? (
                <Button
                  disabled={stop.isPending}
                  onClick={() => stop.mutate(row.id)}
                >
                  Stop production
                </Button>
              ) : (
                !draft && (
                  <Button onClick={() => setDraft(row.settings)}>
                    Use settings
                  </Button>
                )
              )}
            </div>
            {row.signal && (
              <details className="episode-evidence">
                <summary>Story selection and sources</summary>
                <small>
                  {row.signal.feed} · {row.signal.date}
                </small>
                <p>{row.signal.title}</p>
                {row.signal.views && (
                  <p>
                    {row.signal.views.toLocaleString()} page views{" "}
                    {row.signal.week_earlier
                      ? " · " +
                        row.signal.week_earlier.toLocaleString() +
                        " a week earlier"
                      : ""}
                  </p>
                )}
                {row.signal.interest && (
                  <p>{row.signal.interest} estimated searches</p>
                )}
                <ol>
                  {row.sources?.map((s) => (
                    <li key={s.id} value={s.id}>
                      <a href={s.url} target="_blank" rel="noopener noreferrer">
                        {s.title}
                      </a>{" "}
                      · {s.publisher}
                    </li>
                  ))}
                </ol>
                {row.parts?.map((part, i) => (
                  <div className="episode-part" key={i}>
                    <span>
                      {part.vertical ? "Short" : "Chapter " + (i + 1)} ·{" "}
                      {part.title}
                    </span>
                    <span>
                      {part.seconds
                        ? Math.floor(part.seconds / 60) +
                          ":" +
                          String(Math.floor(part.seconds % 60)).padStart(2, "0")
                        : part.words + " words"}
                    </span>
                  </div>
                ))}
              </details>
            )}
            {row.status === "succeeded" && (
              <div className="episode-repeat">
                {row.schedule?.next ? (
                  <>
                    <span>
                      Next local start ·{" "}
                      {new Date(row.schedule.next).toLocaleString()}
                    </span>
                    <Button
                      onClick={() => schedule.mutate({ id: row.id, days: 0 })}
                      disabled={schedule.isPending}
                    >
                      Turn off schedule
                    </Button>
                  </>
                ) : (
                  !rows.some((r) => r.schedule?.next) && (
                    <details>
                      <summary>
                        {row.schedule?.reason
                          ? "Production paused"
                          : "Schedule future episodes"}
                      </summary>
                      <p>
                        Use this reviewed profile for new topics at 21:00 in{" "}
                        {Intl.DateTimeFormat().resolvedOptions().timeZone}.
                        Skips overlapping productions. Files stay in your
                        Library. You publish manually.
                      </p>
                      <div className="episode-actions">
                        {[1, 2].map((days) => (
                          <Button
                            key={days}
                            disabled={schedule.isPending}
                            onClick={() =>
                              schedule.mutate({ id: row.id, days })
                            }
                          >
                            {days === 1
                              ? "Enable nightly"
                              : "Enable every other night"}
                          </Button>
                        ))}
                      </div>
                    </details>
                  )
                )}
              </div>
            )}
            {row.outputs.length > 0 && (
              <div className="episode-cuts">
                {row.outputs.map((id, i) => {
                  const notes = i === row.outputs.length - 1;
                  const label = notes
                    ? "Sources & script"
                    : i
                      ? "Short " + i
                      : "Full film";
                  return (
                    <div key={id}>
                      {!notes && (
                        <button
                          type="button"
                          aria-pressed={playing === id}
                          onClick={() => setPlaying(playing === id ? "" : id)}
                        >
                          {label}
                        </button>
                      )}
                      <a
                        href={artifactUrl(id, "file")}
                        download
                        aria-label={"Download " + label}
                      >
                        <Download size={16} />
                        {notes && label}
                      </a>
                      {!notes && (
                        <a
                          href={
                            "/api" + endpoint + "/" + row.id + "/subtitles/" + i
                          }
                          download
                          aria-label={"English subtitles for " + label}
                        >
                          SRT
                        </a>
                      )}
                    </div>
                  );
                })}
                {row.thumbnail ? (
                  <a
                    className="episode-cover"
                    href={artifactUrl(row.thumbnail, "file")}
                    download
                    aria-label="Download YouTube thumbnail"
                  >
                    <img
                      alt=""
                      loading="lazy"
                      src={artifactUrl(row.thumbnail, "file")}
                    />
                    <span>
                      YouTube thumbnail
                      <br />
                      3840 × 2160 · JPG
                    </span>
                    <Download size={16} />
                  </a>
                ) : row.thumbnail_pending ? (
                  <span role="status">Creating thumbnail…</span>
                ) : (
                  <Button
                    disabled={cover.isPending}
                    onClick={() => cover.mutate(row.id)}
                  >
                    Create YouTube thumbnail
                  </Button>
                )}
                {row.outputs.includes(playing) && (
                  <video
                    key={playing}
                    controls
                    playsInline
                    src={artifactUrl(playing, "file")}
                  />
                )}
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}

function EpisodeForm({
  start,
  close,
  onCreated,
}: {
  start: Settings;
  close: () => void;
  onCreated: () => Promise<void>;
}) {
  const [cfg, change] = useState(start);
  const [uploading, setUploading] = useState(false);
  const receipt = useRef({ key: "", id: "" });
  const catalog = useQuery({
    queryKey: ["chat-model-catalog"],
    queryFn: () => api<Catalog>("/chat/model-catalog"),
    staleTime: 30000,
  });
  const models = (catalog.data?.models ?? []).filter(
    (m) =>
      m.provider_key === local &&
      !["unavailable", "needs_inspection"].includes(m.availability),
  );
  const model =
    models.find((m) => m.model_key === cfg.model)?.model_key ||
    models.find((m) => m.availability === "ready")?.model_key ||
    models[0]?.model_key ||
    "";
  const launch = useMutation({
    mutationFn: (body: unknown) =>
      api<Episode>(endpoint, creativeJson("POST", body)),
    onSuccess: onCreated,
  });
  function submit(event: FormEvent) {
    event.preventDefault();
    const body = {
      ...cfg,
      model,
      archive_groups: (cfg.archive && cfg.archive_groups) || undefined,
      public_topic: cfg.public_topic?.trim() || undefined,
      art: cfg.art.trim() || undefined,
      music: cfg.music.trim() || undefined,
    };
    const key = JSON.stringify(body);
    if (receipt.current.key !== key) receipt.current = { key, id: randomId() };
    launch.mutate({ ...body, client_request_id: receipt.current.id });
  }
  const busy = launch.isPending;
  return (
    <form onSubmit={submit}>
      <fieldset disabled={busy}>
        <label>
          Series name
          <input
            required
            maxLength={70}
            value={cfg.channel}
            onChange={(e) => change({ ...cfg, channel: e.target.value })}
          />
        </label>
        <label>
          Public topic for this episode (optional)
          <input
            value={cfg.public_topic ?? ""}
            minLength={2}
            maxLength={95}
            onChange={(e) => change({ ...cfg, public_topic: e.target.value })}
            placeholder="Leave blank to discover a trending story"
          />
          <small>
            Shared with search providers. Use a public name or phrase. Scheduled
            episodes still discover new topics.
          </small>
        </label>
        <label>
          What makes a story worth telling?
          <textarea
            rows={3}
            minLength={3}
            maxLength={800}
            required
            value={cfg.remit}
            onChange={(e) => change({ ...cfg, remit: e.target.value })}
          />
        </label>
        <div className="episode-settings">
          <label>
            Target minutes
            <input
              required
              type="number"
              min={4}
              max={36}
              value={cfg.minutes || ""}
              onChange={(e) =>
                change({ ...cfg, minutes: Number(e.target.value) })
              }
            />
          </label>
          <label>
            Shorts
            <input
              required
              type="number"
              min={1}
              max={3}
              value={cfg.shorts || ""}
              onChange={(e) =>
                change({ ...cfg, shorts: Number(e.target.value) })
              }
            />
          </label>
          <label>
            Narrator
            <select
              value={cfg.voice}
              onChange={(e) => change({ ...cfg, voice: e.target.value })}
            >
              <option value="male">Baritone</option>
              <option value="female">Alto</option>
            </select>
          </label>
        </div>
        <details open={!!start.portrait}>
          <summary>Visual style, score and optional presenter</summary>
          <label>
            Visual style
            <textarea
              maxLength={400}
              minLength={5}
              placeholder="On location, natural color and subtle film grain"
              value={cfg.art}
              onChange={(e) => change({ ...cfg, art: e.target.value })}
            />
          </label>
          <label>
            Instrumental score
            <textarea
              maxLength={370}
              minLength={5}
              placeholder="Muted piano, warm synth pulse, brushed percussion"
              value={cfg.music}
              onChange={(e) => change({ ...cfg, music: e.target.value })}
            />
          </label>
          <label className="episode-check">
            <input
              type="checkbox"
              checked={cfg.motion}
              onChange={(e) => change({ ...cfg, motion: e.target.checked })}
            />
            Generate moving scenes in films and shorts with compatible video
            models
          </label>
          <label className="episode-check">
            <input
              type="checkbox"
              checked={cfg.archive}
              onChange={(e) => change({ ...cfg, archive: e.target.checked })}
            />
            Find archive footage and photos before generating scenes
          </label>
          <small>
            Localune checks public catalogs and previous archive downloads in
            your Library. NASA, Wikimedia Commons and Openverse receive public
            search terms. Matching requires a local vision model. Review usage
            rights before publishing.
          </small>
          {cfg.archive && (
            <>
              <label className="episode-check">
                <input
                  type="checkbox"
                  checked={!!cfg.archive_groups}
                  onChange={(e) =>
                    change({ ...cfg, archive_groups: e.target.checked })
                  }
                />
                Include original group scenes in this documentary
              </label>
              <small>
                For editorial use only. Check the rights of people shown before
                publishing. This choice applies to this episode only.
              </small>
            </>
          )}
          <MediaInput
            kind="image"
            label="Presenter portrait"
            uploadLabel="Upload presenter portrait"
            hint="A portrait you have permission to use replaces the chapter openers with a speaking presenter. Leave blank for voice-over."
            imageTypes={["image/png", "image/jpeg", "image/webp"]}
            value={cfg.portrait ?? ""}
            onBusy={setUploading}
            disabled={busy}
            onChange={(portrait) =>
              change({ ...cfg, portrait: portrait || null })
            }
          />
        </details>
        <UnifiedModelPicker
          providerKey={local}
          modelKey={model}
          allowedProvider={local}
          location="local"
          busy={busy}
          onSelect={(m) => change({ ...cfg, model: m.model_key })}
        />
        <ErrorNotice error={catalog.error ?? launch.error} />
        <p>
          Uses public trend feeds and sends public search terms to the web.
          Local generation may take hours. Review sources, synthetic media
          disclosures and rights before posting. Runs once and saves privately
          to Library.
        </p>
        <div className="episode-actions">
          <Button type="submit" disabled={!model || uploading || busy}>
            <Radio size={16} />
            Research and produce
          </Button>
          <Button type="button" onClick={close}>
            Cancel
          </Button>
        </div>
      </fieldset>
    </form>
  );
}
