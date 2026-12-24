import { workflowCards } from "../src/pages/workflow-cards";
import type { Artifact, Run } from "../src/api";
import { initialDefinition } from "../src/components/creative/creative-project";
import type { CreativeDetail } from "../src/components/creative/creative-context";
import type {
  StudioMaterial,
  StudioRevision,
} from "../src/pages/studio-material";

const hardware = {
  cpu: { utilization: 12, temperature_c: 45 },
  memory: {
    total_mib: 32768,
    used_mib: 12288,
    available_mib: 20480,
    swap_used_mib: 0,
    swap_total_mib: 0,
  },
  disk: { total_bytes: 1e12, used_bytes: 3e11, free_bytes: 7e11 },
  load: {},
  gpus: [
    {
      index: 0,
      uuid: "demo-gpu",
      name: "NVIDIA GeForce RTX 4070",
      utilization: 4,
      memory_used_mib: 6144,
      memory_total_mib: 12288,
      temperature_c: 39,
      fan_percent: 25,
      power_watts: 22,
    },
  ],
};

const now = new Date().toISOString();
const stamp = {
  version: 1,
  created_at: now,
  updated_at: now,
  archived_at: null,
};
const project = {
  ...initialDefinition(),
  ...stamp,
  id: "relay",
  name: "November Relay",
  description: "A visual companion to the album Borrowed Morning.",
};
project.identity.colors = ["#F0BF77", "#182339", "#F4F7FF"];
project.identity.visual_direction =
  "Coastal light, film grain, a quiet horizon.";
project.identity.audio_direction =
  "Close vocals and unhurried electric guitars.";
const film: StudioMaterial = {
  ...stamp,
  id: "brass",
  creative_project_id: project.id,
  title: "Brass Key · album teaser",
  brief:
    "A short journey from the last train in Tokyo to the first light on the coast. End on the album cover.",
  options: project.defaults,
};
const revision: StudioRevision = {
  id: "cut",
  material_id: film.id,
  parent_revision_id: null,
  source_run_id: "cut",
  position: 1,
  sources: {},
  project_snapshot: { name: project.name, version: 1 },
  options: film.options,
  brief: film.brief,
  created_at: now,
  storyboard: {
    title: film.title,
    concept: film.brief,
    hook: "What would you open with your last key?",
    audio: "voice_music",
    voice_direction: "Intimate, unhurried.",
    music_brief: "Lead with the opening guitar of Brass Key.",
    scenes: [
      [
        "lanterns",
        "Last train",
        "Lanterns glow above a ramen counter.",
        "I kept the key long after the lock was gone.",
      ],
      [
        "coast",
        "First light",
        "Pull back from the cliffs at dawn.",
        "Some doors open only on the way back.",
      ],
      [
        "album",
        "Borrowed Morning",
        "Hold on the album cover.",
        "November Relay. Borrowed Morning.",
      ],
    ].map(([source_artifact_id, title, visual_brief, narration]) => ({
      source_artifact_id,
      title,
      visual_brief,
      narration,
      purpose: title,
      duration_frames: 300,
      visual_kind: "image",
      framing: "Slow push in",
      eyebrow: "",
      body: "",
      points: [],
      reference_artifact_ids: [],
      layout: "full_bleed",
      media_motion: "auto",
      media_fit: "cover",
      media_start_seconds: 0,
    })),
  },
};
const agent = {
  id: "morning",
  name: "Morning briefing",
  description: "A short reading list for breakfast.",
  goal: "Every morning, find three local AI releases from the last day. Link to the original announcements and explain what changed.",
  system_prompt: "Check dates and cite each source.",
  model: "Qwen3",
  tools: ["web_search"],
  search_query: "local AI releases",
  fetch_urls: [],
  trigger: "cron",
  cron_expr: "0 8 * * *",
  schedule_timezone: "Europe/Warsaw",
  interval_seconds: null,
  run_at: null,
  maximum_runtime: 600,
  output_expectation: "A three-item briefing with links.",
  project_id: null,
  enabled: false,
  updated_at: now,
  next_run_at: null,
  last_run_at: null,
  last_status: "",
  failure_count: 0,
  effective_permissions: ["network_read"],
  runs: [],
};
const model = {
  id: "qwen",
  filename: "Qwen3-8B-Q4_K_M.gguf",
  relative_path: "models/Qwen3-8B-Q4_K_M.gguf",
  root_label: "Localune",
  category: "llm",
  format: "gguf",
  size_bytes: 5030000000,
  family: "qwen3",
  quantization: "Q4_K_M",
  capabilities: ["chat"],
  availability: "present",
  discovered_at: now,
};
const names = {
  images: "Midnight in Tokyo",
  video: "First light",
  speech: "The Last Ferry",
  music: "Brass Key",
  avatars: "Maya · studio introduction",
  timeline: "Coastal cut",
  effects: "Ocean waves",
};
const sampleDrafts: Partial<
  Record<CreativeDetail["capability"], CreativeDetail["draft"]>
> = {
  avatars: {
    image: "maya",
    audio: "narrator",
    voiceMode: "text",
    speechText:
      "Za chwilę pokażę wam, jak powstał ten teledysk. Zaczęło się od jednego zdjęcia i kilku słów.",
  },
  timeline: {
    manifest: {
      fps: 24,
      width: 1280,
      height: 704,
      clips: ["motion", "shore"].map((artifact_id, index) => ({
        artifact_id,
        in_frame: 12,
        out_frame: 156,
        start_frame: index * 144,
        gain: 0.6,
        muted: false,
        fade_in_frames: 6,
        fade_out_frames: 12,
      })),
      tracks: [
        {
          artifact_id: "narrator",
          in_sample: 0,
          duration_frames: 105,
          start_frame: 54,
          gain: 1,
          muted: false,
          fade_in_frames: 4,
          fade_out_frames: 6,
        },
      ],
    },
  },
  images: {
    prompt:
      "A ramen counter in Tokyo at midnight. Rain on glass, warm paper lanterns, a cook at work.",
    width: 1536,
    height: 864,
  },
  video: {
    prompt:
      "Glide slowly over a rocky coastline at sunrise. Let the waves break in the foreground.",
  },
  music: {
    caption:
      "Intimate rock ballad. Warm close vocals, fingerpicked electric guitar and a rising final chorus.",
    instrumental: false,
    lyrics:
      "[Verse]\nI kept a brass key in the pocket of my coat\nLong after the lock was gone",
    duration: 240,
  },
  speech: {
    text: "The last ferry leaves at nine. Tonight, the man on the pier has two tickets and no luggage.",
  },
};
const sessions = new Map<string, CreativeDetail>();
function session(
  capability: CreativeDetail["capability"],
  title: string,
  id: string,
) {
  const row: CreativeDetail = {
    ...stamp,
    id,
    capability,
    title,
    draft: {},
    next_before: null,
    turns: [],
  };
  sessions.set(id, row);
  return row;
}
export function seedWorkspaces(runs: Run[], library: Artifact[]) {
  sessions.clear();
  const results: Record<string, string> = {
    images: "lanterns",
    video: "motion",
    music: "brass",
  };
  for (const key of Object.keys(names) as Array<keyof typeof names>) {
    const row = session(key, names[key], key);
    row.draft = structuredClone(sampleDrafts[key] ?? {});
    const run = runs.find((item) => item.id === results[key]);
    if (run)
      row.turns.push({
        id: run.id,
        task_id: run.task_id,
        position: 1,
        parent_turn_id: null,
        run_id: run.id,
        parameters: row.draft,
        feedback: "",
        created_at: run.created_at,
        run,
        artifacts: library.filter((a) => a.id === run.id),
      });
  }
}

// Peak envelope of the existing original-voice.mp3 sample (512 equal windows).
export const sampleWaveform = {
  id: "narrator-waveform",
  status: "succeeded",
  metadata: {
    waveform: {
      peaks: Array.from(
        atob(
          "AAECHyQcIBoZGhgVFxgXFxghIiMjJiQfISAhICIfIR4cHCAfFhAJChITERALAwEBAQEOLCEYEAsJBwYFBgYGBQUGBgcQND4oLSksKSkoKComKCorKSotKiwsKy0vMC4uLi8tLzIvMTMiKxcfEQICCB02MDEtKSUjHRsaHiIrNDYzPEJEPj9HSUxERUJEPjw6MissMDAzMC8tKiMdGBMPBwQCAgI9NxEwPDg5IyMoKgMCAgEBAQckLConJicmLTMwMjAxMSsPCQQBAgEBAwgbIB0cGxsbGRYWFxUZExMRDw0PDgwKCgkHBgQCAQEAAAAAAAAAAAAAAAAACAQBAAAAAAAAAAAAAAAAAAAAAAAAAAEBAQEBAQICAgICAgICAgICAgICAgEBAgEBAQEBAAAAAAAAAAAAAAAAAAABAQIGHzk1Ojg5NktMSUpMTUxGQ0A9NTg8ODIaFw4GAgMPCFNEQT04Oj04OTk3FhUfODk2NjMuLi8uKyskHxsbIyUpLjIyNCk4KRkeJC0cEkZAREpFPTo6Nzw2MS0qJicmJSIjIRsVDAYCAgQIBiwmKyclIh8dGxsZGhkZGhkYFRQTExIREQ8ODAoLCwkJCAcICAUEAQAAAAAABgIBAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        (c) => c.charCodeAt(0) / 255,
      ),
    },
  },
};

// Workspaces autosave even when switching tabs. Only draft edits live in this tab.
export function editDraft(
  path: string,
  method: string,
  body: BodyInit | null | undefined,
) {
  if (method === "POST" && path === "/api/timelines/waveforms/narrator")
    return sampleWaveform;
  if (!path.startsWith("/api/creative/sessions") || typeof body !== "string")
    return;
  const data = JSON.parse(body);
  if (
    method === "POST" &&
    path === "/api/creative/sessions" &&
    Object.hasOwn(names, data.capability)
  ) {
    return session(data.capability, data.title, crypto.randomUUID());
  }
  const row = sessions.get(path.slice("/api/creative/sessions/".length));
  if (method === "PATCH" && row && data.draft) {
    row.draft = data.draft;
    row.version++;
    return row;
  }
}
const memory = {
  id: "visuals",
  scope: "global",
  scope_id: "",
  content:
    "For November Relay, use warm film grain, coastal light and a quiet horizon.",
  memory_type: "preference",
  tags: ["album", "artwork"],
  confidence: null,
  pinned: true,
  enabled: true,
  ...stamp,
};
export const paths = new Set([
  "/",
  "/home",
  "/chat",
  "/workflows",
  "/studio",
  "/studio/series",
  "/studio/projects",
  "/studio/new",
  "/studio/relay",
  "/studio/materials/new",
  "/studio/materials/brass",
  "/images",
  "/video",
  "/audio",
  "/avatars",
  "/live",
  "/video-swap",
  "/talk",
  "/agents",
  "/agents/morning",
  "/library",
  "/runs",
  "/models",
  "/models/qwen",
  "/models/discover",
  "/memory",
  "/memory/new",
  "/memory/visuals",
  "/setup/models",
  "/coding",
  "/projects",
  "/projects/new",
  "/system",
  "/system/diagnostics",
  "/settings",
  ...[
    "general",
    "providers",
    "generation",
    "integrations",
    "security",
    "access",
    "users",
    "maintenance",
    "updates",
  ].map((s) => "/settings/" + s),
]);
export function workspace(route: string, q: URLSearchParams) {
  const active = q.get("archived") !== "true";
  switch (route) {
    case "/creative/sessions":
      return active && !q.get("creative_project_id")
        ? [...sessions.values()]
            .reverse()
            .filter((row) => row.capability === q.get("capability"))
        : [];
    case "/creative/projects":
      return active ? [project] : [];
    case "/creative/projects/relay":
      return project;
    case "/creation/workflows":
      return workflowCards.map(({ id, entry }) => ({
        id,
        entry,
      }));
    case "/studio/episodes":
      return [];
    case "/studio/materials":
      return active ? [film] : [];
    case "/studio/materials/brass":
      return film;
    case "/studio/materials/brass/revisions":
      return [revision];
    case "/studio/materials/brass/revisions/cut":
      return revision;
    case "/studio/materials/brass/exports":
    case "/studio/materials/brass/revisions/cut/production":
      return { runs: [], artifacts: [] };
    case "/memory":
      return (!q.get("scope") || q.get("scope") === "global") &&
        memory.content.toLowerCase().includes(q.get("q")?.toLowerCase() ?? "")
        ? [memory]
        : [];
    case "/memory/visuals":
      return memory;
    case "/memory/personal/settings":
      return {
        use: true,
        learn: false,
        revision: 0,
        local_provider: "",
        local_model: "",
        recent_runs: [],
        forgotten_topics: 0,
      };
    case "/agents":
      return [agent];
    case "/agents/morning":
      return agent;
    case "/agents/tools":
      return [
        {
          name: "web_search",
          description: "Search public pages and cite the sources.",
          required_permissions: ["network_read"],
          operational: true,
        },
      ];
    case "/models": {
      const items = model.filename
        .toLowerCase()
        .includes(q.get("q")?.toLowerCase() ?? "")
        ? [model]
        : [];
      return { items, total: items.length, latest_scan: null };
    }
    case "/models/qwen":
      return model;
    case "/setup/catalog":
      return {
        entries: [],
        hardware,
        platform_notice:
          "Install Localune to check which models fit your computer.",
      };
    case "/maintenance/backups":
    case "/runtimes":
    case "/audio/models":
    case "/audio/music/models":
    case "/avatars/models":
    case "/video/models":
    case "/models/compatibility":
    case "/models/definitions":
      return { items: [], total: 0 };
    case "/images/models":
      return {
        items: [
          {
            id: "qwen",
            definition_id: null,
            name: "Qwen Image",
            backend: "qwen",
            available: true,
            modes: ["t2i", "img2img", "recompose"],
            maximum_references: 8,
          },
          {
            id: "realesrgan",
            definition_id: null,
            name: "RealESRGAN",
            backend: "qwen",
            available: true,
            modes: ["upscale"],
            maximum_references: 1,
          },
        ],
        defaults: {
          revision: 0,
          choices: {
            t2i: "qwen",
            img2img: "qwen",
            recompose: "qwen",
            upscale: "realesrgan",
          },
        },
      };
    case "/images/capabilities":
    case "/avatars/capabilities":
    case "/audio/music/capabilities":
    case "/timelines/capabilities":
    case "/audio/effects/capabilities":
    case "/audio/transcription/capabilities":
    case "/studio/materials/renderer/capabilities":
      return { available: true };
    case "/audio/capabilities":
      return {
        available: true,
        languages: ["pl", "en"],
        engines: {
          fish_s2_pro: {
            available: true,
            readiness: "ready",
            voice_sources: ["model", "reference"],
          },
        },
      };
    case "/video/capabilities":
      return { available: true, modes: ["generate", "animate"] };
    case "/system/hardware":
      return hardware;
    case "/system/status":
      return {
        counts: {},
        workers: [],
        scheduler: { available: true, last_heartbeat: now },
        leases: [],
        held_lease_count: 0,
        stale_lease_count: 0,
      };
    case "/system/gpu-processes":
      return { processes: [], truncated: false, sampled_at: now, status: "ok" };
    case "/system/diagnostics":
      return {
        checks: [
          { name: "Demo workspace", status: "ok", detail: "Sample data only" },
        ],
      };
    case "/maintenance":
      return {
        schema_revision: "0056",
        schema_head: "0056",
        database: "db/ai-station.sqlite",
        journal_mode: "wal",
        schema_current_matches_head: true,
        active_runs: 0,
        interrupted_runs: [],
        interrupted_run_count: 0,
        summary:
          "Sample workstation. Backups are available after installation.",
      };
    case "/mcp/settings":
      return {
        endpoint: "http://localhost:8765/mcp",
        private_https_endpoints: [],
        capabilities: [],
        tokens: [],
        credentials: [],
        enabled: false,
      };
    case "/inference/settings":
      return {
        enabled: false,
        can_manage_endpoints: true,
        loopback_base_url: null,
        private_base_urls: [],
        endpoints: [],
        credentials: [],
        requests: [],
      };
    case "/live/capabilities":
    case "/video-swap/capabilities":
      return {
        available: false,
        reason: "Install Localune to use your camera and microphone.",
      };
  }
  if (route.startsWith("/creative/sessions/"))
    return sessions.get(route.slice("/creative/sessions/".length));
  return [];
}
