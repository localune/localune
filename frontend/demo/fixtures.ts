import { paths, workspace, seedWorkspaces, sampleWaveform } from "./workspaces";
import type { Artifact } from "../src/api";
import { version } from "../package.json";

export const pl = location.pathname.startsWith("/pl/");
export const t = (en: string, polish: string) => (pl ? polish : en);
const now = Date.now();
const time = (minutes: number) => new Date(now - minutes * 60000).toISOString();
export const visitor = {
  id: "tour",
  username: "demo",
  display_name: "Demo",
  enabled: true,
  is_admin: true,
  mfa_enabled: false,
  created_at: time(1000),
};
const provider = {
  id: "local",
  key: "local-openai-compatible",
  name: "Local model",
  kind: "openai-compatible",
  location: "local",
  endpoint: "",
  default_model: "Qwen3",
  models: ["Qwen3"],
  builtin: true,
  enabled: true,
  status: "available",
  error: null,
  secret_ref: "",
  secret_source: "none",
  secret_present: false,
};

const catalog: [string, string, string, number, number, number, number?][] = [
  [
    "lanterns",
    "Midnight in Tokyo",
    "showcase/lanterns.webp",
    248728,
    1536,
    864,
  ],
  [
    "shore",
    "At water’s edge",
    "showcase/text-video-with-sound.mp4",
    7829217,
    1280,
    704,
    8,
  ],
  [
    "album",
    "Borrowed Morning",
    "borrowed-morning/cover.webp",
    230366,
    960,
    960,
  ],
  ["brass", "Brass Key", "borrowed-morning/02.mp3", 7981539, 0, 0, 285],
  [
    "maya",
    "Maya · studio portrait",
    "showcase/maya-edited.webp",
    114712,
    896,
    1152,
  ],
  [
    "narrator",
    "Studio voice",
    "showcase/original-voice.mp3",
    39981,
    0,
    0,
    4.584,
  ],
  ["fox", "First snow", "showcase/snow.webp", 231642, 1536, 864],
  ["coast", "The coast", "showcase/coastal-original.webp", 293804, 1344, 768],
  [
    "motion",
    "The coast in motion",
    "showcase/coastal-with-sound.mp4",
    2286302,
    1280,
    704,
    8,
  ],
  ["citron", "Citron", "showcase/citron.webp", 181592, 1024, 1024],
  ["ferry", "The Last Ferry", "showcase/ferry-en.mp3", 185493, 0, 0, 24],
  ["dub", "Ostatni prom", "showcase/ferry-pl.mp3", 850282, 0, 0, 27],
  ["orbit", "Orbit", "showcase/orbit.webp", 181352, 1024, 1024],
  [
    "signals",
    "Little Signals",
    "showcase/little-signals.mp3",
    1801965,
    0,
    0,
    45,
  ],
];
export function artifactUrl(id: string) {
  const file = catalog.find(([key]) => key === id)?.[2];
  if (!file) throw new Error("Unknown demo file");
  return "/assets/" + file;
}
const library: Artifact[] = catalog.map(
  ([id, title, file, size_bytes, width, height, duration_seconds], i) => {
    const type = file.endsWith(".mp4")
      ? "video"
      : file.endsWith(".mp3")
        ? "audio"
        : "image";
    return {
      id,
      title,
      type,
      original_filename: title + "." + file.split(".").pop(),
      size_bytes,
      created_at: time(i * 48 + 1),
      mime_type:
        type +
        "/" +
        (type === "audio" ? "mpeg" : type === "video" ? "mp4" : "webp"),
      run_id: null,
      parent_artifact_ids:
        id === "motion" ? ["coast"] : id === "dub" ? ["ferry"] : [],
      metadata: {
        ...(width ? { width, height } : {}),
        duration_seconds,
        ...(["brass", "signals"].includes(id)
          ? { capability: "audio.music" }
          : {}),
      },
    };
  },
);
const examples: [string, string, [string, string, string][]][] = [
  [
    "tokyo",
    t("Midnight in Tokyo", "Północ w Tokio"),
    [
      [
        t(
          "Photograph a ramen bar in Tokyo at midnight. Rain, paper lanterns, a cook at work.",
          "Pokaż bar z ramenem w Tokio o północy. Deszcz, lampiony i kucharz przy pracy.",
        ),
        t("Here’s the view from the street.", "Tak wygląda od strony ulicy."),
        "lanterns",
      ],
    ],
  ],
  [
    "music",
    t("An album for November Relay", "Płyta zespołu November Relay"),
    [
      [
        t(
          "Design a sleeve for Borrowed Morning, the debut album by November Relay.",
          "Zaprojektuj okładkę debiutanckiej płyty zespołu November Relay. Tytuł to Borrowed Morning.",
        ),
        t("Here’s the album cover.", "Oto okładka płyty."),
        "album",
      ],
      [
        t(
          "Let me hear the second track, Brass Key. I want a rock ballad that builds to a big chorus.",
          "Chcę posłuchać drugiego utworu, Brass Key. Niech to będzie rockowa ballada z mocnym refrenem.",
        ),
        t(
          "Track 02 · Brass Key · 4 min 45 sec",
          "Utwór 02 · Brass Key · 4 min 45 s",
        ),
        "brass",
      ],
    ],
  ],
  [
    "film",
    t("Turn a photo into a film", "Od zdjęcia do filmu"),
    [
      [
        t(
          "Photograph a burgundy vintage coupe parked by a Mediterranean harbour.",
          "Pokaż klasyczne bordowe coupé w porcie nad Morzem Śródziemnym.",
        ),
        t("Here’s the opening frame.", "Oto pierwszy kadr."),
        "coast",
      ],
      [
        t(
          "Now bring it to life. Add the sound of the water and keep the shot going for eight seconds.",
          "Teraz ożyw ten kadr. Dodaj dźwięk wody. Ujęcie ma trwać osiem sekund.",
        ),
        t(
          "Here’s the clip with its soundtrack.",
          "Film z dźwiękiem jest gotowy.",
        ),
        "motion",
      ],
    ],
  ],
  [
    "ferry",
    t("The Last Ferry in Polish", "Ostatni prom po polsku"),
    [
      [
        t(
          "Play the original English clip from The Last Ferry.",
          "Odtwórz angielski fragment The Last Ferry.",
        ),
        t("The Last Ferry · English", "The Last Ferry · angielski"),
        "ferry",
      ],
      [
        t(
          "Make a Polish version. Keep it natural, as if the story were written in Polish.",
          "Przygotuj polską wersję. Niech brzmi, jakby historia od początku była napisana po polsku.",
        ),
        t("Ostatni prom · Polish", "Ostatni prom · polski"),
        "dub",
      ],
    ],
  ],
  [
    "wild",
    t("A fox in the snow", "Lis w śniegu"),
    [
      [
        t(
          "Catch a red fox mid-pounce in the mountains of Japan, from ground level.",
          "Uchwyć rudego lisa w połowie skoku w japońskich górach. Perspektywa z poziomu śniegu.",
        ),
        t("I kept the camera close to the snow.", "Aparat tuż nad śniegiem."),
        "fox",
      ],
    ],
  ],
  [
    "studio",
    t("A fragrance campaign", "Kampania perfum"),
    [
      [
        t(
          "Create a square campaign shot for a citrus fragrance. Heavy glass, pale amber liquid, a charcoal cap.",
          "Stwórz kwadratowe zdjęcie do kampanii perfum cytrusowych. Grube szkło, jasny bursztynowy płyn i grafitowy korek.",
        ),
        t(
          "Here’s the still life for the campaign.",
          "Oto zdjęcie do kampanii.",
        ),
        "citron",
      ],
    ],
  ],
];
const chats = examples.map(([id, title, pairs], index) => ({
  id,
  title,
  provider: provider.key,
  provider_name: provider.name,
  provider_location: "local",
  model: "Qwen3",
  system_prompt: "",
  temperature: 0.7,
  max_tokens: 4096,
  execution_mode: "assistant",
  settings_version: 1,
  updated_at: time(index * 100 + 2),
  auto_summary: true,
  summary_update: null,
  summary: null,
  active_run: null,
  messages: pairs.flatMap(([request, response, asset], i) =>
    [request, response].map((content, j) => ({
      id: id + "-" + i + "-" + j,
      role: j ? "assistant" : "user",
      content,
      metadata: {},
      created_at: time(index * 100 + 10 - i * 2 - j),
      run_id: null,
      run_status: null,
      error_message: "",
      ...(j && {
        task_status: "succeeded",
        controller_steps: [
          {
            index: 1,
            tool:
              asset === "ferry" || asset === "dub"
                ? "audio.speech"
                : asset === "brass"
                  ? "audio.music"
                  : asset === "motion"
                    ? "video.generate"
                    : "image.generate",
            status: "succeeded",
            run_id: asset,
            reason: request,
            sources: [],
            result: { artifacts: library.filter((a) => a.id === asset) },
          },
        ],
      }),
    })),
  ),
}));
const runs = library
  .filter((a) => ["brass", "lanterns", "motion"].includes(a.id))
  .map((a) => ({
    id: a.id,
    task_id: a.id,
    agent_id: null,
    project_id: null,
    parent_run_id: null,
    capability:
      a.type === "image"
        ? "image.generate"
        : a.type === "audio"
          ? "audio.music"
          : "video.generate",
    status: "succeeded",
    executor_type: "media",
    execution_target: "host",
    summary: a.title ?? a.original_filename,
    parameters: {},
    error_type: "",
    error_message: "",
    effective_permissions: [],
    created_at: a.created_at,
    started_at: a.created_at,
    finished_at: a.created_at,
    actual_gpu: "0",
    requested_gpu: "auto",
    worker_id: "demo",
  }));
export const resetWorkspaces = () => seedWorkspaces(runs, library);
resetWorkspaces();
export function hasExample(path: string) {
  return (
    paths.has(path) ||
    runs.some((run) => path === "/runs/" + run.id) ||
    chats.some(({ id }) => path === "/chat/" + id) ||
    library.some(({ id }) => path === "/library/" + id)
  );
}
export function read(url: URL) {
  const route = url.pathname.slice(4),
    q = url.searchParams;
  if (route === "/chat/conversations")
    return q.get("archived")
      ? []
      : chats.filter((chat) =>
          chat.title.toLowerCase().includes(q.get("q")?.toLowerCase() || ""),
        );
  if (route.startsWith("/chat/conversations/"))
    return chats.find((c) => route === "/chat/conversations/" + c.id);
  if (route === "/chat/providers") return [provider];
  if (route.startsWith("/chat/providers/")) return provider;
  if (route === "/chat/preferences")
    return {
      version: 0,
      mode: "assistant",
      web_search_enabled: true,
      provider: provider.key,
      model: provider.default_model,
      send_key: "enter",
    };
  if (route === "/library/trash-count") return { count: 0 };
  if (route === "/runs")
    return runs.filter(
      (run) =>
        (!q.get("status") || q.get("status") === run.status) &&
        !q.get("agent_id") &&
        !q.get("project_id"),
    );
  if (route === "/runs/" + sampleWaveform.id) return sampleWaveform;
  if (route.startsWith("/runs/")) {
    const run = runs.find((row) => route.split("/")[2] === row.id);
    if (run && route.endsWith("/events"))
      return [
        "run.queued",
        "run.started",
        "artifact.created",
        "run.succeeded",
      ].map((event_type, i) => ({
        id: run.id + i,
        sequence: i + 1,
        event_type,
        payload: {},
        created_at: run.created_at,
      }));
    return run;
  }
  if (route.startsWith("/timelines/sources/")) {
    const source = library.find((row) => row.id === route.split("/")[3]);
    if (source?.type === "video")
      return {
        artifact_id: source.id,
        kind: "video",
        title: source.title,
        width: 1280,
        height: 704,
        frames: 192,
        fps: 24,
      };
    if (source?.id === "narrator")
      return {
        artifact_id: source.id,
        kind: "audio",
        title: source.title,
        sample_rate: 24000,
        channels: 1,
        samples: 108480,
      };
  }
  if (route === "/artifacts") {
    if (q.has("run_id")) return library.filter((a) => a.id === q.get("run_id"));
    const kind = q.get("kind"),
      search = q.get("search")?.toLowerCase() || "";
    return library.filter(
      (a) =>
        q.get("view") !== "trash" &&
        (!kind || kind === "media" || kind === "all" || a.type === kind) &&
        a.title?.toLowerCase().includes(search),
    );
  }
  if (route.startsWith("/artifacts/")) {
    const id = route.split("/")[2],
      item = library.find((a) => a.id === id);
    if (route.endsWith("/lineage"))
      return {
        id,
        sources: library.filter((a) =>
          item?.parent_artifact_ids.includes(a.id),
        ),
        derived: library.filter((a) => a.parent_artifact_ids.includes(id)),
      };
    return item;
  }
  if (route.endsWith("/llama")) return { models: [], instances: [] };
  if (route === "/dashboard")
    return {
      active_run_count: 0,
      enabled_agent_count: 0,
      active_runs: [],
      upcoming: [],
      agents: [],
      conversations: chats,
      artifacts: library.slice(0, 4),
      runtimes: [],
    };
  if (route === "/admin/users") return [visitor];
  if (route === "/chat/provider") return provider;
  if (route === "/maintenance/updates")
    return {
      current_version: version,
      channel: "stable",
      installation: { installed: false, apply_available: false },
    };
  if (route === "/generation/preferences")
    return { revision: 0, enabled: false, model: "", target_language: "en" };
  if (route === "/health") return { version, status: "ok" };
  return workspace(route, q);
}
