import { podcast, short } from "./workflow-cards";
import { useId, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowUpRight,
  AudioLines,
  Bot,
  Camera,
  Film,
  Image,
  Mic,
  Music,
  ScanFace,
  Sparkles,
  Video,
  WandSparkles,
  type LucideIcon,
} from "lucide-react";

type Starter = {
  title: string;
  detail: string;
  icon: LucideIcon;
} & ({ prompt: string; hint: string } | { path: string });

const voice: Starter = {
  title: "Clone your voice",
  icon: Mic,
  detail: "Voice sample → new speech",
  path: "/audio",
};
const groups: { label: string; items: Starter[] }[] = [
  { label: "Featured", items: [podcast, short, voice] },
  {
    label: "Images & video",
    items: [
      {
        title: "Generate an image",
        icon: Image,
        detail: "Describe a scene",
        prompt:
          "Create a wide cinematic image of a burgundy vintage coupe parked in a Mediterranean harbor at dawn. Soft mist, wet cobblestones and golden light.",
        hint: "Edit the scene and choose a local image model in Images if you need to set one up.",
      },
      {
        title: "Animate a still",
        icon: Film,
        detail: "Image → short film",
        path: "/video",
      },
      {
        title: "Plan a production",
        icon: WandSparkles,
        detail: "Organize scenes in Studio",
        path: "/studio",
      },
    ],
  },
  {
    label: "Voice & avatars",
    items: [
      voice,
      {
        title: "Animate a portrait",
        icon: ScanFace,
        detail: "Portrait + speech → avatar",
        path: "/avatars",
      },
      {
        title: "Live face swap",
        icon: Camera,
        detail: "Change your look on camera",
        path: "/live",
      },
    ],
  },
  {
    label: "Podcasts",
    items: [
      podcast,
      {
        title: "Translate an episode",
        icon: AudioLines,
        detail: "New language, same voice",
        prompt:
          "Retell the entire podcast in natural Polish using my voice sample. Preserve names, numbers, examples and caveats. Use your own words and export one MP3.",
        hint: "Use Add podcast and Add recording for the episode and a separate voice sample. Use only material and voices you have permission to reuse.",
      },
      {
        title: "Make a theme song",
        icon: Music,
        detail: "Compose a custom intro",
        path: "/audio?mode=music",
      },
    ],
  },
  {
    label: "Agents",
    items: [
      {
        title: "Morning briefing",
        icon: Bot,
        detail: "Draft a daily research agent",
        prompt:
          "Create an agent that prepares a brief every weekday at 8 AM on new local AI models. Include source links. Save it as a draft for review.",
        hint: "Review the schedule, sources and permissions in Agents before enabling the task.",
      },
      {
        title: "Build an agent",
        icon: Sparkles,
        detail: "Choose tools and a schedule",
        path: "/agents",
      },
      {
        title: "Review past work",
        icon: Video,
        detail: "Open your media and files",
        path: "/library",
      },
    ],
  },
];

export default function ChatStarters({
  onDraft,
  busy,
}: {
  onDraft: (prompt: string, hint: string) => void;
  busy: boolean;
}) {
  const [selected, setSelected] = useState(0);
  const id = useId();
  const list = useRef<HTMLDivElement>(null);
  function move(event: KeyboardEvent<HTMLButtonElement>, i: number) {
    const count = groups.length;
    const next =
      event.key === "ArrowRight"
        ? (i + 1) % count
        : event.key === "ArrowLeft"
          ? (i + count - 1) % count
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? count - 1
              : null;
    if (next === null) return;
    event.preventDefault();
    setSelected(next);
    list.current?.querySelectorAll("button")[next]?.focus();
  }
  return (
    <div className="chat-starters">
      <div
        ref={list}
        role="tablist"
        aria-label="Explore Localune"
        className="starter-tabs"
      >
        {groups.map(({ label }, i) => (
          <button
            type="button"
            key={label}
            id={id + "-tab-" + i}
            role="tab"
            aria-controls={id + "-panel-" + i}
            aria-selected={selected === i}
            tabIndex={selected === i ? 0 : -1}
            onClick={() => setSelected(i)}
            onKeyDown={(event) => move(event, i)}
          >
            {label}
          </button>
        ))}
      </div>
      {groups.map(({ label, items }, i) => (
        <div
          key={label}
          role="tabpanel"
          className="starter-cards"
          id={id + "-panel-" + i}
          aria-labelledby={id + "-tab-" + i}
          hidden={i !== selected}
        >
          {items.map((item) => {
            const content = (
              <>
                <item.icon size={21} aria-hidden="true" />
                <strong>{item.title}</strong>
                <span>{item.detail}</span>
                <ArrowUpRight size={15} aria-hidden="true" />
              </>
            );
            return "path" in item ? (
              <Link key={item.title} to={item.path}>
                {content}
              </Link>
            ) : (
              <button
                type="button"
                key={item.title}
                disabled={busy}
                onClick={() => onDraft(item.prompt, item.hint)}
              >
                {content}
              </button>
            );
          })}
        </div>
      ))}
    </div>
  );
}
