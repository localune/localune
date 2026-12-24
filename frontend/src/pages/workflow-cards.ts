import {
  Clapperboard,
  Film,
  Megaphone,
  Podcast,
  type LucideIcon,
} from "lucide-react";

type Card = {
  id: string;
  title: string;
  icon: LucideIcon;
  detail: string;
  description: string;
} & (
  | { entry: "studio"; path: string }
  | { entry: "chat"; prompt: string; hint: string }
);

export const podcast = {
  id: "podcast-retelling",
  entry: "chat",
  title: "Retell a podcast",
  icon: Podcast,
  detail: "Full episode → narrated MP3",
  description:
    "Turn an episode into a fresh narration in your voice. Choose a different language in the draft if you like.",
  prompt:
    "Retell this entire podcast in my voice, using fresh wording. Keep the names, examples and arguments in order. Return one MP3.",
  hint: "Attach an MP3 or MP4 with Add podcast, or paste a link and enable Web search. Use Add recording for a separate voice sample. Use a voice and episode you have permission to reuse.",
} as const satisfies Card;
export const short = {
  id: "avatar-retelling",
  entry: "chat",
  title: "Remake a YouTube Short",
  icon: Clapperboard,
  detail: "Video → talking avatar",
  description:
    "Give a short video a new presenter. Bring a portrait, a voice sample and a link or video file.",
  prompt:
    "Make a talking avatar with this portrait and voice sample. Retell the first 30 seconds of my YouTube video in different words. Keep the main points and the original language.",
  hint: "Paste a public YouTube link into this message, enable Web search and attach a portrait and voice sample you have permission to use.",
} as const satisfies Card;
export const workflowCards = [
  {
    id: "documentary-series",
    entry: "studio",
    title: "Documentary series",
    icon: Film,
    detail: "Film · Shorts · Thumbnail",
    description:
      "Set a direction for your channel. Review a researched English episode, vertical cuts with captions and a thumbnail.",
    path: "/studio/series",
  },
  {
    id: "reference-spot",
    entry: "chat",
    title: "Make a brand film",
    icon: Megaphone,
    detail: "Reference video + logo → MP4",
    description:
      "Use the pace and framing of a reference video to direct a new commercial for your business.",
    prompt:
      "Create an original 30-second ad for my business. Use the reference film for pacing and camera direction, generate new shots and end on my attached logo.",
    hint: "Name your business and describe what you sell. Add a logo and a reference video, or paste a public video link and enable Web search.",
  },
  podcast,
  short,
] as const satisfies readonly Card[];

export function chatWorkflow(id: string | null) {
  const card = workflowCards.find((item) => item.id === id);
  return card?.entry === "chat" ? card : undefined;
}
