import { useScreenAwake } from "../lib/screen-awake";
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AudioLines,
  Globe,
  ImagePlus,
  Mic,
  MicOff,
  Phone,
  PhoneOff,
  Plus,
  Send,
  Square,
  Trash2,
  UserRound,
  Video,
} from "lucide-react";
import RecordingButton from "../components/media/RecordingButton";
import { voiceSample } from "../lib/voice-sample";
import { accountEpoch } from "../lib/account-storage";
import { api } from "../api";
import { PageTitle, ErrorNotice } from "../components/common";
import MediaInput from "../components/media/MediaInput";
import { Button } from "../components/ui/button";
import { AvatarCall, type CallState } from "../lib/avatar-call";
import { randomId } from "../lib/random-id";
import { SearchSources } from "./ChatWebSearch";
import { TalkKnowledge, type KnowledgeFile } from "./TalkKnowledge";
import VideoOnly from "./VideoOnly";
import "./talk.css";

const roles = {
  general: [
    "General assistant",
    "Chat about any topic, explore ideas and get practical explanations.",
  ],
  custom: ["Custom", "Describe a role and how the avatar should respond."],
  support: [
    "Customer support",
    "Clarifies the problem, guides callers step by step and suggests a human handoff if needed.",
  ],
  reception: [
    "Receptionist",
    "Welcomes visitors, answers practical questions and leaves booking confirmation to staff.",
  ],
  santa: [
    "Santa Claus",
    "Tells playful stories, invites children to choose what happens next and avoids personal questions.",
  ],
};

const empty = {
  name: "",
  portrait: "",
  voice: "",
  language: "auto",
  model: "",
  persona: "",
  role: "general" as keyof typeof roles,
  response_length: "adaptive",
  documents: [] as KnowledgeFile[],
  grounded: false,
  meeting_web: false,
  knowledge: "",
  pronunciation: "",
  authorized: false,
  web: false,
  images: false,
};
type Profile = typeof empty;
type Saved = { id: string; version: number; profile: Profile };
type Options = {
  profiles: Saved[];
  models: { id: string; name: string; size_bytes?: number }[];
};
const initial: CallState = { stage: "Preparing", ready: false };
const languages = {
  auto: "Follow the speaker",
  pl: "Polski",
  en: "English",
  de: "Deutsch",
  es: "Español",
  fr: "Français",
  it: "Italiano",
  pt: "Português",
};

export default function Talk() {
  const [videoOnly, setVideoOnly] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraLabel, setCameraLabel] = useState(false);
  const [meeting, setMeeting] = useState(false);
  const catalog = useQuery({
    queryKey: ["talk-profiles"],
    queryFn: () => api<Options>("/live/avatars"),
    refetchOnWindowFocus: false,
    staleTime: 0,
  });
  const capability = useQuery({
    queryKey: ["talk-capability"],
    enabled: !videoOnly,
    queryFn: () =>
      api<{
        available: boolean;
        reason?: string;
        renderer?: string;
        meeting_camera?: "v4l2" | "pipewire";
      }>("/live/capabilities?mode=conversation"),
  });
  const [draft, setDraft] = useState<Saved>();
  const [state, setState] = useState<CallState>(initial);
  const [busy, setBusy] = useState(false);
  const [upload, setUpload] = useState(false);
  const [calling, setCalling] = useState(false);
  const [volume, setVolume] = useState(200);
  const [muted, setMuted] = useState(false);
  const [text, setText] = useState("");
  const [image, setImage] = useState("");
  const [error, setError] = useState("");
  const canvas = useRef<HTMLCanvasElement>(null);
  const call = useRef<AvatarCall | undefined>(undefined);
  const list = catalog.data?.profiles ?? [];
  const models = catalog.data?.models ?? [];
  const blank = {
    id: "",
    version: 0,
    profile: { ...empty, model: models[0]?.id ?? "" },
  };
  const current = draft ?? list[0] ?? blank;
  const p = current.profile;
  const webEnabled = p.web && (!meeting || !!p.meeting_web);
  const disabled = busy || upload || calling;
  useScreenAwake(calling);
  const canSave = !!(
    p.name.trim() &&
    p.model &&
    p.portrait &&
    p.voice &&
    p.authorized
  );
  const update = (fields: Partial<Profile>) => {
    setDraft({ ...current, profile: { ...p, ...fields } });
    setError("");
  };
  const select = (value: Saved) => {
    setDraft(value);
    setState(initial);
    setError("");
    setText("");
    setImage("");
  };
  useEffect(() => {
    const stop = () => call.current?.stop();
    window.addEventListener("pagehide", stop);
    return () => {
      window.removeEventListener("pagehide", stop);
      const active = call.current;
      call.current = undefined;
      active?.stop();
    };
  }, []);
  async function record(file: File) {
    const epoch = accountEpoch();
    const data = new FormData();
    data.append("file", await voiceSample(file));
    if (epoch !== accountEpoch()) return;
    const result = await api<{ id: string }>("/audio/uploads", {
      method: "POST",
      body: data,
    });
    if (epoch === accountEpoch())
      update({ voice: result.id, authorized: false });
  }
  async function save() {
    if (
      current.id &&
      JSON.stringify(list.find((item) => item.id === current.id)?.profile) ===
        JSON.stringify(p)
    )
      return current;
    const item = await api<Saved>(
      "/live/avatars/" + (current.id || randomId()),
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...p, expected_version: current.version }),
      },
    );
    setDraft(item);
    void catalog.refetch();
    return item;
  }
  async function prepare(withMic?: boolean, startMeeting = false) {
    if (disabled || !canSave) return;
    setError("");
    setBusy(true);
    try {
      if (withMic === undefined) {
        await save();
        return;
      }
      setState(initial);
      setMeeting(startMeeting);
      setCalling(true);
      setMuted(!withMic);
      const active: AvatarCall = new AvatarCall(
        canvas.current!,
        p.language,
        (patch) => {
          if (call.current === active) setState((s) => ({ ...s, ...patch }));
        },
        (message) => {
          if (call.current !== active) return;
          call.current = undefined;
          setCalling(false);
          setMeeting(false);
          setState((s) => ({ ...s, ready: false }));
          setError(message ?? "");
        },
        p.web && (!startMeeting || !!p.meeting_web),
      );
      if (startMeeting) active.setCameraLabel(cameraLabel);
      call.current = active;
      if (!startMeeting) active.setVolume(volume);
      await active.unlock();
      const saved = await save();
      if (call.current === active) {
        if (startMeeting)
          await active.start(saved.id, saved.version, false, true);
        else await active.start(saved.id, saved.version, withMic);
      }
    } catch (e) {
      call.current?.stop();
      setMeeting(false);
      setCalling(false);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    if (
      !window.confirm(
        "Delete this avatar profile? Its chat history and library files will stay in your account.",
      )
    )
      return;
    setBusy(true);
    try {
      await api("/live/avatars/" + current.id + "?version=" + current.version, {
        method: "DELETE",
      });
      await catalog.refetch();
      select(blank);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function submit(action: "ask" | "web" | "image") {
    if (!state.ready || !text.trim() || !call.current) return;
    const prompt = text.trim();
    setError("");
    setText("");
    if (action !== "image") {
      void call.current.ask(prompt, action === "web");
      return;
    }
    try {
      const receipt = await api<{ run: { id: string } }>(
        "/live/sessions/" + state.runId + "/ask",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            client_request_id: randomId(),
            text: prompt,
            image: true,
          }),
        },
      );
      setImage(receipt.run.id);
    } catch (e) {
      setText(prompt);
      setError((e as Error).message);
    }
  }
  const labelControl = (
    <label className="talk-camera-label">
      <input
        type="checkbox"
        checked={cameraLabel}
        onChange={(event) => {
          const show = event.target.checked;
          setCameraLabel(show);
          call.current?.setCameraLabel(show);
        }}
      />
      Show “Localune · AI AVATAR” on video
    </label>
  );
  const header = (
    <>
      <PageTitle
        eyebrow={
          videoOnly
            ? "LIVE · VIDEO ONLY"
            : meeting
              ? "LIVE · MEETING"
              : "LIVE · PRIVATE"
        }
        title={videoOnly ? "Avatar camera" : "Talk to an avatar"}
        action={
          !videoOnly && !calling && list.length ? (
            <Button
              variant="secondary"
              disabled={disabled}
              onClick={() => select(blank)}
            >
              <Plus size={16} />
              New avatar
            </Button>
          ) : undefined
        }
      >
        {videoOnly
          ? "Speak into your microphone and your portrait follows your voice. You do all the talking."
          : meeting
            ? "Connect your AI avatar to a meeting on this computer."
            : "Bring a portrait and a voice. Ask a question in your own language."}
      </PageTitle>
      <div className="talk-modes" role="group" aria-label="Avatar mode">
        <button
          disabled={disabled || cameraActive}
          aria-pressed={!videoOnly}
          onClick={() => setVideoOnly(false)}
        >
          <AudioLines size={16} />
          AI conversation
        </button>
        <button
          disabled={disabled || cameraActive}
          aria-pressed={videoOnly}
          onClick={() => setVideoOnly(true)}
        >
          <Video size={16} />
          Video only
        </button>
      </div>
      <ErrorNotice error={catalog.error} />
    </>
  );
  if (videoOnly)
    return (
      <div className="talk">
        {header}
        <VideoOnly
          profiles={list}
          selected={current.id}
          onActive={setCameraActive}
        />
      </div>
    );
  return (
    <div className="talk">
      {header}
      <ErrorNotice error={capability.error} />
      {capability.data && !capability.data.available && (
        <p className="notice">
          {capability.data.reason || "Live speech is unavailable."}
        </p>
      )}
      {(error || state.error) && (
        <p role="alert" className="notice">
          {error || state.error}
        </p>
      )}
      {meeting ? (
        <section className="panel talk-meeting" aria-label="Meeting devices">
          <div>
            <strong>Choose these devices in Teams</strong>
            <p>
              {state.stage === "Connecting" && !state.camera
                ? "Connecting audio. If Chrome asks for microphone access, allow it to find the virtual devices."
                : !state.camera
                  ? "Preparing your meeting devices. Wait for the avatar before joining."
                  : state.camera === "pipewire"
                    ? "This camera uses PipeWire. If it is missing, share the avatar window instead."
                    : "Use computer audio. Join the meeting yourself when the avatar is ready."}
            </p>
          </div>
          {labelControl}
          <dl>
            <div>
              <dt>Camera</dt>
              <dd>
                {(state.camera ?? capability.data?.meeting_camera) ===
                "pipewire"
                  ? "Localune-Camera"
                  : state.camera === "v4l2"
                    ? "Localune Camera"
                    : "Checking at start"}
              </dd>
            </div>
            <div>
              <dt>Microphone</dt>
              <dd>Localune Mic</dd>
            </div>
            <div>
              <dt>Speaker</dt>
              <dd>Localune Meeting</dd>
            </div>
          </dl>
          {state.ready && (
            <div
              className="talk-return"
              role="status"
              data-route={state.speakerRoute}
            >
              {state.speakerRoute === "disconnected" ? (
                <>
                  <strong>No audio connection to Localune Meeting</strong>
                  <p>
                    On this computer, open the meeting app’s audio settings and
                    select Localune Meeting as the speaker. If already selected,
                    switch to another speaker and back. Keep Localune Mic as the
                    microphone.
                  </p>
                </>
              ) : state.speakerRoute === "connected" ? (
                <>
                  <strong>Localune Meeting has an audio connection</strong>
                  <p>
                    {muted
                      ? "Listening is paused. Select Listen to meeting when ready."
                      : "Ask someone on another device to speak. Check the incoming level below."}
                  </p>
                </>
              ) : state.speakerRoute === "unknown" ? (
                <strong>Cannot check the meeting speaker connection</strong>
              ) : (
                <strong>Checking meeting speaker…</strong>
              )}
              {!muted && (
                <label>
                  Incoming meeting audio{" "}
                  <meter min="0" max="1" value={state.level || 0} />
                </label>
              )}
            </div>
          )}
          <p>
            Tell participants who the AI avatar represents. Get consent before
            listening. Your meeting app sends voice and video to participants.
            Transcribed questions and answers stay in Chat. Use a profile with
            only information you can share.
          </p>
          <p>
            Allow microphone access to find devices. Listening starts paused.
            Mute in Teams before ending the call to prevent a switch to your
            computer microphone.
          </p>
          {state.ready && calling && !!state.outputs?.length && (
            <label className="talk-monitor">
              Monitor in headphones
              <select
                defaultValue=""
                onChange={async (event) => {
                  const select = event.currentTarget;
                  try {
                    await call.current?.monitorOn(select.value);
                  } catch {
                    select.value = "";
                    setError(
                      "Could not start headphone monitoring. Check the selected output.",
                    );
                  }
                }}
              >
                <option value="">Off</option>
                {state.outputs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.label}
                  </option>
                ))}
              </select>
            </label>
          )}
          {state.ready && calling && (
            <Button
              variant="secondary"
              onClick={() => {
                try {
                  call.current?.openAvatarWindow();
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              Open avatar window
            </Button>
          )}
        </section>
      ) : (
        !calling && (
          <section
            className="panel talk-meeting-start"
            aria-label="Meeting mode"
          >
            <div>
              <strong>Use your avatar in Teams or another meeting app</strong>
              <p>
                {capability.data?.meeting_camera
                  ? "Share the avatar’s camera and voice with apps on this computer. Listening starts paused. You join the meeting yourself."
                  : "Open Localune on localhost as an administrator. Meetings need FlashHead and an Ubuntu desktop with PipeWire."}
              </p>
            </div>
            {capability.data?.meeting_camera && labelControl}
            {capability.data?.meeting_camera && p.web && (
              <label className="talk-camera-label">
                <input
                  disabled={disabled}
                  type="checkbox"
                  checked={!!p.meeting_web}
                  onChange={(e) => update({ meeting_web: e.target.checked })}
                />
                Allow participants to request web searches
              </label>
            )}
            <Button
              variant="secondary"
              disabled={
                disabled ||
                !canSave ||
                !capability.data?.available ||
                !capability.data.meeting_camera
              }
              onClick={() => void prepare(false, true)}
            >
              <Video size={16} /> Start meeting
            </Button>
          </section>
        )
      )}
      <div className="talk-layout">
        <section
          className="panel talk-stage"
          aria-label={meeting ? "Meeting call" : "Private call"}
        >
          <div className="talk-screen">
            {p.portrait && !state.ready && (
              <img
                src={"/api/artifacts/" + p.portrait + "/thumbnail"}
                alt="Selected avatar"
              />
            )}
            {!p.portrait && (
              <div className="talk-placeholder">
                <UserRound size={68} strokeWidth={1} />
                <strong>Your avatar</strong>
                <span>Choose a portrait to begin</span>
              </div>
            )}
            <canvas
              width="512"
              height="512"
              hidden={!state.ready}
              ref={canvas}
              aria-label="Animated AI avatar"
            />
            <span className="talk-tag">
              AI AVATAR
              {capability.data?.renderer === "flashhead-lite"
                ? " · FlashHead Lite"
                : ""}
            </span>
            <div className="talk-status" role="status">
              <i className={state.ready ? "ready" : ""} />
              {calling ? state.stage : "Offline"}
              {state.ready && !muted && (
                <meter
                  min="0"
                  max="1"
                  value={state.level || 0}
                  aria-label="Microphone level"
                />
              )}
            </div>
          </div>
          {calling ? (
            <div className="talk-buttons">
              <Button
                variant="secondary"
                disabled={!state.ready}
                onClick={async () => {
                  try {
                    await call.current?.setMuted(!muted);
                    setMuted(!muted);
                  } catch (e) {
                    setError((e as Error).message);
                  }
                }}
              >
                {muted ? <MicOff size={16} /> : <Mic size={16} />}
                {meeting
                  ? muted
                    ? "Listen to meeting"
                    : "Pause listening"
                  : muted
                    ? "Unmute"
                    : "Mute"}
              </Button>
              <Button
                variant="secondary"
                disabled={!state.ready}
                onClick={() => call.current?.interrupt()}
              >
                <Square size={14} />
                Interrupt
              </Button>
              <Button className="talk-end" onClick={() => call.current?.stop()}>
                <PhoneOff size={16} />
                End call
              </Button>
            </div>
          ) : (
            <div className="talk-buttons">
              <Button
                disabled={disabled || !canSave || !capability.data?.available}
                onClick={() => void prepare(true)}
              >
                <Phone size={16} />
                Start voice call
              </Button>
              <Button
                variant="secondary"
                disabled={disabled || !canSave || !capability.data?.available}
                onClick={() => void prepare(false)}
              >
                Start without mic
              </Button>
            </div>
          )}
          {calling && !meeting && (
            <label className="talk-volume">
              Voice volume
              <input
                type="range"
                min="0"
                max="400"
                step="10"
                value={volume}
                aria-label="Voice volume"
                aria-valuetext={volume + "%"}
                onChange={(e) => {
                  const value = Number(e.currentTarget.value);
                  setVolume(value);
                  call.current?.setVolume(value);
                }}
              />
              <span>{volume}%</span>
            </label>
          )}
          {calling && state.cpuTranscription && (
            <p className="muted">
              Low GPU memory. Whisper Small transcribes on the station’s CPU.
              The avatar and language model stay on GPU.
            </p>
          )}
          <p className="muted">
            {meeting && state.stage === "Connecting"
              ? "Waiting for Localune audio devices. Listening will start paused."
              : calling && !state.ready
                ? "Preparing the local models. Building expressions and loading your voice can take a few minutes."
                : meeting
                  ? state.ready
                    ? muted
                      ? "Listening paused. Typed questions can still trigger spoken answers."
                      : "The avatar replies aloud after a pause. Interrupt stops the current answer."
                    : "The avatar will be visible to local camera apps until you end the call. Calls last up to an hour."
                  : state.ready
                    ? "Speak for up to 35 seconds at a time. Pause to send or talk over the avatar to interrupt. Headphones help prevent echo."
                    : "Calls last up to an hour. Starting saves your profile. Audio and video stay live only. Text stays in Chat."}
          </p>
          {state.runId && (
            <div className="talk-links">
              <Link to={"/runs/" + state.runId}>Session details</Link>
              {state.conversation && (
                <Link to={"/chat/" + state.conversation}>Open transcript</Link>
              )}
            </div>
          )}
        </section>
        {calling ? (
          <section className="panel talk-options">
            <h2>{p.name}</h2>
            <div className="talk-said">
              <span>{meeting ? "Meeting or typed question" : "You"}</span>
              <p>{state.question || "Ask by voice or type below."}</p>
            </div>
            <div className="talk-said" aria-live="polite">
              <span>{p.name}</span>
              <p>
                {state.answer ||
                  (state.stage === "Thinking" ? "Thinking…" : "…")}
              </p>
            </div>
            {!!state.localSources?.length && (
              <p className="muted">
                Local references · {state.localSources.join(" · ")}
              </p>
            )}
            {state.webSources && <SearchSources result={state.webSources} />}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void submit("ask");
              }}
            >
              <label>
                Message
                <input
                  disabled={!state.ready}
                  value={text}
                  maxLength={1400}
                  placeholder="Ask a question…"
                  onChange={(e) => setText(e.target.value)}
                />
              </label>
              <div className="talk-buttons">
                <Button disabled={!state.ready || !text.trim()}>
                  <Send size={14} />
                  Send
                </Button>
                {webEnabled && (
                  <Button
                    variant="secondary"
                    type="button"
                    disabled={!state.ready || !text.trim() || text.length > 500}
                    onClick={() => void submit("web")}
                  >
                    <Globe size={14} />
                    Search web
                  </Button>
                )}
                {!meeting && p.images && (
                  <Button
                    variant="secondary"
                    type="button"
                    disabled={!state.ready || !text.trim()}
                    onClick={() => void submit("image")}
                  >
                    <ImagePlus size={14} />
                    Create image
                  </Button>
                )}
              </div>
            </form>
            {webEnabled && (
              <p className="muted">
                Start with “Search the web for…” or “Sprawdź w internecie…”.
                Search web sends the typed query directly.
              </p>
            )}
            {image && (
              <Link className="text-link" to={"/runs/" + image}>
                View image task · may wait for a free GPU
              </Link>
            )}
            <p className="muted">Leaving this page ends the call.</p>
          </section>
        ) : (
          <section className="panel talk-options">
            {list.length > 0 && (
              <label>
                Saved avatars
                <select
                  value={current.id}
                  disabled={disabled}
                  onChange={(e) =>
                    select(
                      list.find((item) => item.id === e.target.value) ?? blank,
                    )
                  }
                >
                  <option value="">New avatar</option>
                  {list.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.profile.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label>
              Local language model
              <select
                value={p.model}
                onChange={(e) => update({ model: e.target.value })}
                disabled={disabled}
              >
                {models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                    {m.size_bytes
                      ? " · " + (m.size_bytes / 1024 ** 3).toFixed(1) + " GiB"
                      : ""}
                  </option>
                ))}
              </select>
            </label>
            <div className="talk-pair">
              <label>
                Name
                <input
                  disabled={disabled}
                  maxLength={64}
                  placeholder="Avatar name"
                  value={p.name}
                  onChange={(e) => update({ name: e.target.value })}
                />
              </label>
              <label>
                Language
                <select
                  disabled={disabled}
                  value={p.language}
                  onChange={(e) => update({ language: e.target.value })}
                >
                  {Object.entries(languages).map(([v, n]) => (
                    <option key={v} value={v}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <MediaInput
              kind="image"
              label="Portrait"
              hint="One face, looking forward · PNG or JPEG"
              value={p.portrait}
              onChange={(portrait) => update({ portrait, authorized: false })}
              disabled={disabled}
              onBusy={setUpload}
            />
            <MediaInput
              kind="audio"
              label="Voice sample"
              hint="Clear speech · WAV · 1–30 seconds"
              value={p.voice}
              onChange={(voice) => update({ voice, authorized: false })}
              disabled={disabled}
              onBusy={setUpload}
              maxAudioSeconds={30}
            />
            {!p.voice && (
              <div className="talk-record">
                <RecordingButton
                  disabled={disabled}
                  onBusy={setUpload}
                  onRecorded={record}
                  maxSeconds={29}
                />
                <p className="muted">
                  Record 5–15 seconds of speech. Finishing saves a voice sample
                  to your library.
                </p>
              </div>
            )}
            <div className="talk-pair">
              <label>
                Role
                <select
                  disabled={disabled}
                  value={p.role ?? "general"}
                  onChange={(e) =>
                    update({ role: e.target.value as keyof typeof roles })
                  }
                >
                  {Object.entries(roles).map(([id, [label]]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Answer length
                <select
                  disabled={disabled}
                  value={p.response_length ?? "adaptive"}
                  onChange={(e) => update({ response_length: e.target.value })}
                >
                  <option value="adaptive">Adapt to the question</option>
                  <option value="brief">Brief</option>
                  <option value="detailed">Detailed</option>
                </select>
              </label>
            </div>
            <p className="muted">{roles[p.role ?? "general"][1]}</p>
            <label>
              Personality &amp; speaking style
              <textarea
                disabled={disabled}
                value={p.persona}
                maxLength={1400}
                rows={2}
                placeholder="A friendly tutor. Give me one example at a time."
                onChange={(e) => update({ persona: e.target.value })}
              />
            </label>
            <TalkKnowledge
              files={p.documents ?? []}
              disabled={disabled}
              onChange={(documents) => update({ documents })}
              onBusy={setUpload}
            />
            <label>
              <input
                type="checkbox"
                disabled={disabled}
                checked={!!p.grounded}
                onChange={(e) =>
                  update({
                    grounded: e.target.checked,
                    ...(e.target.checked
                      ? { web: false, meeting_web: false }
                      : {}),
                  })
                }
              />
              Ask the avatar to use only my files and notes for facts
            </label>
            <p className="muted">
              If information is missing, the avatar is asked to refer callers to
              a person. This also turns off web access.
            </p>
            <label>
              <input
                disabled={disabled || p.grounded}
                type="checkbox"
                checked={p.web}
                onChange={(e) =>
                  update({ web: e.target.checked, meeting_web: false })
                }
              />
              Allow web searches on request
            </label>
            {p.web && (
              <p className="muted">
                Start with “Search the web for…” or “Sprawdź w internecie…”.
                Public queries leave your computer. Meetings need the
                participant permission above.
              </p>
            )}
            <details>
              <summary>Reference notes, pronunciation &amp; images</summary>
              <label>
                Reference notes
                <textarea
                  rows={4}
                  maxLength={4400}
                  disabled={disabled}
                  value={p.knowledge}
                  onChange={(e) => update({ knowledge: e.target.value })}
                  placeholder="Facts to use in the conversation"
                />
              </label>
              <label>
                Pronunciation hints
                <input
                  maxLength={300}
                  disabled={disabled}
                  value={p.pronunciation}
                  onChange={(e) => update({ pronunciation: e.target.value })}
                />
              </label>
              <label>
                <input
                  disabled={disabled}
                  type="checkbox"
                  checked={p.images}
                  onChange={(e) => update({ images: e.target.checked })}
                />
                Allow image tasks in private calls
              </label>
            </details>
            {!models.length && !catalog.isLoading && (
              <Link to="/models" className="text-link">
                Install a local GGUF up to 9 GiB
              </Link>
            )}
            <label>
              <input
                type="checkbox"
                checked={p.authorized}
                disabled={disabled}
                onChange={(e) => update({ authorized: e.target.checked })}
              />
              I have permission to use this portrait and voice.
            </label>
            <div className="talk-buttons">
              <Button
                variant="secondary"
                disabled={disabled || !canSave}
                onClick={() => void prepare()}
              >
                Save avatar
              </Button>
              {current.id && (
                <Button
                  variant="secondary"
                  disabled={disabled}
                  onClick={() => void remove()}
                >
                  <Trash2 size={14} />
                  Delete
                </Button>
              )}
              <span className="muted">
                <AudioLines size={14} /> Local voice
              </span>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
