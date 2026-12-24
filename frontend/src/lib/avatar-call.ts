import type { WebSources } from "../pages/ChatWebSearch";
import { MeetingDevices, type CameraKind } from "./meeting-devices";
import { api, ApiError, type Run } from "../api";
import { randomId } from "./random-id";
import { accountEpoch } from "./account-storage";

const sleep = (ms: number) =>
  new Promise((resolve) => window.setTimeout(resolve, ms));
const encoder = new TextEncoder();
const last = ["failed", "canceled", "interrupted", "succeeded"];
type Detail = {
  messages: {
    role: string;
    content: string;
    run_id: string;
    run_status: string;
    error_message: string;
    metadata?: { web_search?: WebSources; avatar_sources?: string[] };
  }[];
};
export type Stage =
  | "Preparing"
  | "Waiting for GPU"
  | "Connecting"
  | "Listening"
  | "Hearing you"
  | "Transcribing"
  | "Thinking"
  | "Speaking"
  | "Muted";
export type CallState = {
  stage: Stage;
  cpuTranscription?: boolean;
  camera?: CameraKind;
  speakerRoute?: "connected" | "disconnected" | "unknown";
  outputs?: { id: string; label: string }[];
  ready: boolean;
  error?: string;
  question?: string;
  answer?: string;
  webSources?: WebSources;
  localSources?: string[];
  level?: number;
  conversation?: string;
  runId?: string;
};
export type Session = { run: Run; ready: boolean; cpu_transcription?: boolean };

// Retry only a read. Never replay a question or create a second session.
export async function pollCall<T>(
  path: string,
  active: () => boolean,
): Promise<T | undefined> {
  for (let attempt = 0; active(); attempt++) {
    try {
      return await api<T>(path);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 503 || attempt >= 4)
        throw error;
      await sleep(250 * 2 ** attempt);
    }
  }
}

export function envelope(kind: number, turn: number, data: Uint8Array) {
  const msg = new Uint8Array(18 + data.length);
  msg.set([65, 86, 84, 82, 1, kind]);
  new DataView(msg.buffer).setUint32(6, turn);
  msg.set(data, 18);
  return msg;
}

function spokenText(content: string, done: boolean) {
  // Hold an incomplete link across polls. Never feed source addresses to TTS.
  let text = content;
  if (!done) text = text.replace(/\[[^\]]*$/, "");
  return text
    .replace(/\[\d+(?:,\s*\d+)*\]/g, "")
    .replace(/\[([^\]]+)\]\([^)]*(?:\)|$)/g, "$1")
    .replace(/(?:https?:\/\/|www\.)\S+/gi, "")
    .replaceAll(/[*_`#]/g, "")
    .replace(/\s+/g, " ")
    .trimStart();
}

export function phrase(
  text: string,
  done: boolean,
  continuous = false,
  first = true,
) {
  const clean = spokenText(text, done);
  const limit = 320;
  // Aim for complete sentences well inside the voice model’s time limit.
  const target = 235;
  if (done && continuous && clean.length <= target) return clean.trim();
  // Start on a meaningful phrase. Coalesce the tail while the voice is busy
  // so short adjacent sentences share the same synthesis and motion context.
  const window = clean.slice(0, limit + 1);
  let boundary = 0;
  for (const match of window.matchAll(/[.!?…]+[”"»)]?(?=\s)/g)) {
    const end = match.index + match[0].length;
    if (/(?:^|\s)\d{1,2}\.$/.test(window.slice(0, end))) continue;
    if (continuous && boundary >= 55 && end > target) break;
    if (!continuous || (first && end >= 32 && !done))
      return clean.slice(0, end);
    boundary = end;
  }
  if (
    boundary &&
    (clean.length > limit || boundary >= 68 || (done && boundary >= 32))
  )
    return clean.slice(0, boundary);
  if (continuous && clean.length > target) {
    const prefix = clean.slice(0, target);
    const split = Math.max(
      prefix.lastIndexOf(", "),
      prefix.lastIndexOf("; "),
      prefix.lastIndexOf(": "),
    );
    if (split >= 95) return clean.slice(0, split + 1);
  }
  if (continuous && first && !done && clean.length >= 150) {
    const clause = window.slice(60).search(/[,;:](?=\s)/);
    if (clause >= 0) return clean.slice(0, 61 + clause);
  }
  if (clean.length > limit) {
    const split = clean.lastIndexOf(" ", limit);
    return clean.slice(0, split > 0 ? split : limit);
  }
  return done ? clean.trim() : "";
}

export class SpeechQueue {
  private text = "";
  private offset = 0;
  update(content: string, done: boolean) {
    this.text = spokenText(content, done);
  }
  take(done: boolean, continuous: boolean) {
    const rest = this.text.slice(this.offset).trimStart();
    const part = phrase(rest, done, continuous, this.offset === 0);
    if (part) this.offset = this.text.length - rest.length + part.length;
    return part;
  }
}

// Keep the Runner's 15-second packet limit. Split longer questions near a
// low-energy word boundary and wait for each transcript before sending the
// next packet. Each new wire turn invalidates the previous one.
const packetBlocks = 750;
const questionBlocks = 1800;

export function speechPackets(audio: Uint8Array) {
  const pcm = new Int16Array(audio.buffer, audio.byteOffset, audio.length / 2);
  const blocks = pcm.length / 320;
  if (blocks <= packetBlocks) return [audio];
  // Prefer sustained pauses over momentary drops inside a word. Weight the
  // 160 ms on each side towards the cut and keep at least 3 s of context.
  const power = new Float64Array(blocks);
  for (let i = 0; i < pcm.length; i++)
    power[Math.floor(i / 320)] += pcm[i] ** 2;
  const packets: Uint8Array[] = [];
  let start = 0;
  while (blocks - start > packetBlocks) {
    const count = Math.ceil((blocks - start) / packetBlocks);
    const mid = start + Math.round((blocks - start) / count);
    const from = Math.max(start + 150, blocks - (count - 1) * packetBlocks);
    const to = Math.min(blocks - (count - 1) * 150, start + packetBlocks);
    let cut = mid;
    let best = Infinity;
    for (let b = from; b <= to; b++) {
      let energy = 0;
      for (let i = 0; i < 8; i++) {
        energy += (8 - i) * (power[b - 1 - i] + power[b + i]);
      }
      if (
        energy < best ||
        (energy === best && Math.abs(b - mid) < Math.abs(cut - mid))
      ) {
        best = energy;
        cut = b;
      }
    }
    packets.push(audio.subarray(start * 640, cut * 640));
    start = cut;
  }
  packets.push(audio.subarray(start * 640));
  return packets;
}

export class SpeechGate {
  private recent: Int16Array[] = [];
  private recording: Int16Array[] = [];
  private loud = 0;
  private quiet = 0;
  private floor = 0.002;
  private voiced = 0;
  private overflow = false;
  reset() {
    this.recent = [];
    this.recording = [];
    this.loud = 0;
    this.quiet = 0;
    this.voiced = 0;
    this.overflow = false;
  }
  push(block: Int16Array, playing: boolean) {
    const level =
      Math.sqrt(block.reduce((s, x) => s + x * x, 0) / block.length) / 32768;
    const speaking =
      level > Math.max(playing ? 0.046 : 0.011, this.floor * 3.1);
    let start = false;
    let utterance: Uint8Array | undefined;
    let ended = false;
    let tooLong = false;
    if (this.recording.length === 0) {
      this.recent.push(block);
      if (this.recent.length > 12) this.recent.shift();
      if (!speaking)
        this.floor = 0.96 * this.floor + 0.04 * Math.min(level, 0.014);
      this.loud = speaking ? this.loud + 1 : Math.max(0, this.loud - 1);
      if (this.loud >= (playing ? 5 : 3)) {
        this.recording = this.recent;
        this.voiced = this.loud;
        this.recent = [];
        start = true;
      }
    } else {
      if (this.recording.length < questionBlocks) this.recording.push(block);
      else this.overflow = true;
      if (speaking) this.voiced++;
      this.quiet = speaking ? 0 : this.quiet + 1;
      if (this.quiet >= 32) {
        ended = true;
        tooLong = this.overflow;
        if (!tooLong && this.voiced >= 7) {
          const pcm = new Int16Array(this.recording.length * 320);
          this.recording.forEach((v, i) => pcm.set(v, i * 320));
          utterance = new Uint8Array(pcm.buffer);
        }
        this.reset();
      }
    }
    return { level, start, utterance, ended, tooLong };
  }
}

// Gain acts on playback only. A fixed soft knee leaves quiet samples linear
// and restrains peaks without a compressor's changing gain between sentences.
export function voiceCurve() {
  const curve = new Float32Array(4097);
  for (let i = 0; i < curve.length; i++) {
    const sample = 4 * (i / 2048 - 1);
    const x = Math.abs(sample);
    curve[i] =
      x <= 0.7
        ? sample
        : Math.sign(sample) * (0.7 + 0.28 * Math.tanh((x - 0.7) / 0.28));
  }
  return curve;
}

export class AvatarCall {
  private playbackGain?: GainNode;
  setVolume(percent: number) {
    if (!Number.isFinite(percent)) return;
    const gain = Math.max(0, Math.min(400, percent)) / 400;
    if (!this.playbackGain) {
      this.playbackGain = this.context.createGain();
      const limiter = this.context.createWaveShaper();
      limiter.curve = voiceCurve();
      this.playbackGain.gain.value = gain;
      this.playbackGain.connect(limiter).connect(this.context.destination);
    } else {
      this.playbackGain.gain.setTargetAtTime(
        gain,
        this.context.currentTime,
        0.012,
      );
    }
  }
  private context: AudioContext;
  private socket?: WebSocket;
  private stream?: MediaStream;
  private node?: AudioWorkletNode;
  private gate = new SpeechGate();
  private listening: Uint8Array[] = [];
  private transcript: string[] = [];
  private sources = new Set<AudioBufferSourceNode>();
  private turn = 0;
  private generation = 0;
  private stopped = false;
  private meeting?: MeetingDevices;
  private meetingInput?: string;
  private cameraLabel = false;
  private lastPublished = -1;
  private muted = false;
  private connected = false;
  private epoch = accountEpoch();
  private heartbeat = 0;
  private ticker = 0;
  private run = "";
  private chat = "";
  private task = "";
  private activeAudio = false;
  private canAppend = false;
  private unconfirmed = "";
  private continuous = false;
  private queue = new SpeechQueue();
  private playback = 0;
  private expected = 0;
  private idle?: ImageBitmap;
  private received = 0;
  private presented = 0;
  private idleIndex = 0;
  private frames: { when: number; image: ImageBitmap; index: number }[] = [];
  private pending = Promise.resolve();
  private finished = true;
  private measuring = 0;
  private lastFrame = 0;

  constructor(
    private canvas: HTMLCanvasElement,
    private language: string,
    private update: (state: Partial<CallState>) => void,
    private onClose: (error?: string) => void,
    private webOnRequest = false,
  ) {
    this.context = new AudioContext({ latencyHint: "interactive" });
  }
  unlock() {
    return this.context.resume();
  }
  private stage(stage: Stage) {
    if (!this.stopped) this.update({ stage });
  }
  private note() {
    this.stage(this.muted ? "Muted" : "Listening");
  }
  private fail = (cause: unknown) =>
    this.stop(
      cause instanceof Error ? cause.message : "The avatar connection closed.",
    );
  private valid() {
    return !this.stopped && accountEpoch() === this.epoch;
  }
  async start(id: string, version: number, withMic: boolean, meeting = false) {
    try {
      await this.context.resume();
      if (!this.valid()) return;
      if (meeting) {
        this.meeting = new MeetingDevices(this.fail);
        this.muted = true;
        this.meeting.checkSupport(this.context);
      } else if (withMic) await this.enableMic();
      else this.muted = true;
      if (!this.valid()) return;
      const result = await api<Session>("/live/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          client_request_id: randomId(),
          mode: "conversation",
          ...(meeting ? { meeting: true } : {}),
          avatar_id: id,
          avatar_version: version,
          maximum_seconds: 3600,
        }),
      });
      this.run = result.run.id;
      if (!this.valid()) {
        this.cancelRun();
        return;
      }
      this.chat = String(result.run.parameters.avatar_conversation_id);
      this.continuous = result.run.parameters.renderer === "flashhead-lite";
      this.update({ runId: this.run, conversation: this.chat });
      let current = result;
      while (this.valid() && !current.ready) {
        if (last.includes(current.run.status))
          throw new Error(
            current.run.error_message || "Avatar preparation ended.",
          );
        this.stage(
          current.run.status === "queued" ? "Waiting for GPU" : "Preparing",
        );
        await sleep(650);
        if (!this.valid()) return;
        const refreshed = await pollCall<Session>(
          "/live/sessions/" + this.run,
          () => this.valid(),
        );
        if (!refreshed || !this.valid()) return;
        current = refreshed;
      }
      if (!this.valid()) return;
      this.update({ cpuTranscription: current.cpu_transcription });
      this.stage("Connecting");
      const camera = current.run.parameters.meeting_camera;
      const socket = (this.socket = new WebSocket(
        (location.protocol === "https:" ? "wss://" : "ws://") +
          location.host +
          "/api/live/sessions/" +
          this.run +
          "/stream",
      ));
      socket.binaryType = "arraybuffer";
      socket.onclose = () =>
        this.stop("Connection ended. Start a new call to resume.");
      socket.onerror = () => this.stop("The secure media connection failed.");
      socket.onopen = () => {
        if (!this.valid()) {
          socket.close();
          return;
        }
        this.heartbeat = window.setInterval(() => {
          if (!this.valid()) this.stop();
          else this.send(4);
        }, 9000);
        // Admit the stream before waiting on a browser permission dialog.
        // The runner expires unclaimed sessions after 15 seconds.
        if (this.meeting)
          void this.connectMeeting(this.meeting, camera).catch(this.fail);
        else this.draw();
      };
      socket.onmessage = ({ data }) => {
        if (!this.valid()) return;
        this.pending = this.pending
          .then(async () => {
            if (this.valid()) await this.receive(data);
          })
          .catch(this.fail);
      };
    } catch (e) {
      this.fail(e);
    }
  }
  private async connectMeeting(devices: MeetingDevices, camera: unknown) {
    if (camera !== "v4l2" && camera !== "pipewire")
      throw new Error("Meeting devices unavailable.");
    try {
      const { device, outputs } = await devices.open(this.context);
      if (!this.valid()) return;
      this.meetingInput = device;
      await this.enableMic();
      if (this.valid()) this.update({ camera, outputs });
    } catch (error) {
      if (error instanceof DOMException) {
        if (error.name === "NotAllowedError")
          throw new Error(
            "Allow microphone access for Localune in Chrome to use the virtual meeting devices.",
          );
        if (["NotFoundError", "OverconstrainedError"].includes(error.name))
          throw new Error(
            "Chrome lost the Localune audio devices. Check PipeWire on this computer and start a new meeting.",
          );
      }
      throw error;
    }
  }
  private async enableMic() {
    if (this.meeting && !this.meetingInput)
      throw new Error("Waiting for Localune Return.");
    if (!navigator.mediaDevices?.getUserMedia)
      throw new Error(
        "Open the private HTTPS address or localhost to use your microphone.",
      );
    await this.context.audioWorklet.addModule(
      new URL("./avatar-mic.js?no-inline", import.meta.url),
    );
    if (!this.valid()) return;
    const mic = await navigator.mediaDevices.getUserMedia({
      video: false,
      audio: this.meetingInput
        ? {
            channelCount: 1,
            deviceId: { exact: this.meetingInput },
            echoCancellation: false,
            noiseSuppression: false,
            autoGainControl: false,
          }
        : {
            channelCount: 1,
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
    });
    if (!this.valid()) {
      mic.getTracks().forEach((t) => t.stop());
      return;
    }
    if (
      this.meetingInput &&
      mic.getAudioTracks()[0]?.getSettings().deviceId !== this.meetingInput
    ) {
      mic.getTracks().forEach((t) => t.stop());
      throw new Error(
        "Meeting return changed. Check Localune Meeting devices.",
      );
    }
    if (this.meeting) mic.getAudioTracks()[0].enabled = false;
    this.stream = mic;
    mic.getAudioTracks()[0].onended = () =>
      this.stop("Microphone disconnected.");
    this.node = new AudioWorkletNode(this.context, "avatar-mic");
    const input = this.context.createMediaStreamSource(mic);
    input.connect(this.node).connect(this.context.destination);
    this.meeting?.tap(input);
    this.node.port.onmessage = ({ data }) => {
      if (!this.connected || !this.valid()) return;
      // The audio clock keeps running with Teams in front. Hidden pages
      // cannot depend on requestAnimationFrame or throttled window timers.
      if (this.meeting) this.draw();
      if (this.muted) return;
      const signal = this.gate.push(data, this.sources.size > 0);
      if (++this.measuring % 5 === 0)
        this.update({ level: Math.min(1, signal.level * 8) });
      if (signal.start) {
        this.interrupt();
        this.stage("Hearing you");
      }
      if (signal.utterance) {
        this.stage("Transcribing");
        this.listening = speechPackets(signal.utterance);
        this.listenNext();
      } else if (signal.ended) {
        if (signal.tooLong)
          this.update({
            error:
              "Please split your question into shorter parts (up to 35 seconds each).",
          });
        this.note();
      }
    };
  }
  private listenNext() {
    const packet = this.listening.shift();
    if (!packet) return;
    const body = new Uint8Array(packet.length + 2);
    body.set(encoder.encode(this.language === "auto" ? "**" : this.language));
    body.set(packet, 2);
    this.send(1, body);
  }
  async monitorOn(id: string) {
    await this.meeting?.monitorOn(id);
  }
  setCameraLabel(show: boolean) {
    this.cameraLabel = show;
  }
  openAvatarWindow() {
    this.meeting?.popout();
  }
  async setMuted(value: boolean) {
    if (this.meeting && value) this.interrupt();
    if (!value && !this.stream) await this.enableMic();
    this.muted = value;
    this.gate.reset();
    this.stream?.getAudioTracks().forEach((t) => (t.enabled = !value));
    this.update({ level: 0 });
    if (!this.activeAudio && !this.task) this.note();
  }
  private send(kind: number, data: Uint8Array = encoder.encode(".")) {
    if (this.socket?.readyState !== WebSocket.OPEN) return;
    if (kind !== 4 && kind !== 6) this.turn++;
    this.socket.send(envelope(kind, this.turn, data));
  }
  private async receive(data: ArrayBuffer | string) {
    if (typeof data === "string") {
      const msg = JSON.parse(data);
      if (msg.error)
        throw new Error("The avatar session stopped: " + msg.error);
      if (
        this.meeting &&
        ["connected", "disconnected", "unknown"].includes(msg.meeting_speaker)
      ) {
        this.update({ speakerRoute: msg.meeting_speaker });
        return;
      }
      if (msg.turn !== this.turn) return;
      if (msg.can_append === true && this.continuous && this.activeAudio) {
        this.unconfirmed = "";
        this.canAppend = true;
        this.speakNext();
        return;
      }
      if (typeof msg.transcript === "string") {
        this.transcript.push(msg.transcript.trim());
        if (this.listening.length) {
          this.listenNext();
          return;
        }
        const parts = this.transcript;
        this.transcript = [];
        const question = parts.join(" ");
        if (parts.some((part) => !part) || question.length > 1400) {
          this.update({
            error: "I missed part of that. Please try a shorter question.",
          });
          this.note();
        } else void this.ask(question);
      } else if (msg.complete) {
        this.canAppend = false;
        this.activeAudio = false;
        this.speakNext();
      }
      return;
    }
    const view = new DataView(data);
    if (
      data.byteLength < 21 ||
      view.getUint32(0) !== 0x41565452 ||
      view.getUint8(4) !== 1
    )
      throw new Error("Invalid avatar frame");
    const turn = view.getUint32(6);
    // Number every binary frame, even when an interrupt discards it.
    const index = ++this.received;
    // Keep frame numbers in sync without queuing video while permission is pending.
    if (this.meeting && !this.stream) return;
    const idle = view.getUint8(5) === 18;
    if (!idle && turn !== this.turn) return;
    const image = await createImageBitmap(
      new Blob([data.slice(idle ? 18 : 1938)], { type: "image/jpeg" }),
    );
    if (!this.valid() || (!idle && turn !== this.turn)) {
      image.close();
      return;
    }
    if (idle) {
      this.idle?.close();
      this.idle = image;
      this.idleIndex = index;
      if (this.lastFrame === -1) this.lastFrame = 0;
      if (!this.connected) {
        this.connected = true;
        this.update({ ready: true });
        this.note();
      }
      return;
    }
    if (view.getUint32(10) !== 0 || view.getUint32(14) !== this.expected) {
      image.close();
      throw new Error("Speech frames arrived out of order.");
    }
    this.expected += 960;
    const buffer = this.context.createBuffer(1, 960, 24000);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < 960; i++)
      samples[i] = view.getInt16(18 + 2 * i, true) / 32768;
    const next = this.context.currentTime;
    // One lookahead window plus a synthesis batch and network jitter.
    // Preserve a continuous sample clock through successive phrases.
    if (this.playback < next + 0.005)
      this.playback = next + (this.continuous ? 0.55 : 0.46);
    if (this.frames.length >= 120 || this.playback > next + 5) {
      image.close();
      throw new Error("Playback fell behind. Keep this tab visible.");
    }
    const source = this.context.createBufferSource();
    source.buffer = buffer;
    source.connect(this.playbackGain ?? this.context.destination);
    this.meeting?.tap(source);
    this.sources.add(source);
    source.onended = () => {
      this.sources.delete(source);
      source.disconnect();
      if (!this.activeAudio) this.speakNext();
    };
    source.start(this.playback);
    this.frames.push({ image, index, when: this.playback });
    this.playback += 0.04;
    this.stage("Speaking");
  }
  private draw = () => {
    if (!this.valid()) return;
    const now = this.context.currentTime - (this.context.outputLatency || 0);
    const ctx = this.canvas.getContext("2d");
    let changed = false;
    while (this.frames.length && this.frames[0].when <= now) {
      const next = this.frames.shift()!;
      ctx?.drawImage(next.image, 0, 0, 512, 512);
      changed = true;
      this.presented = next.index;
      this.lastFrame = next.when;
      next.image.close();
    }
    if (this.idle && this.lastFrame + 0.12 < now && this.lastFrame !== -1) {
      ctx?.drawImage(this.idle, 0, 0, 512, 512);
      changed = true;
      this.presented = this.idleIndex;
      this.lastFrame = -1;
    }
    if (!this.meeting) this.ticker = requestAnimationFrame(this.draw);
    else if (
      ctx &&
      this.connected &&
      (changed || now - this.lastPublished >= 0.5)
    ) {
      // During a synthesis gap keep the current portrait live. A stalled or
      // disconnected page still triggers the camera watchdog.
      if (
        this.presented &&
        this.socket?.readyState === WebSocket.OPEN &&
        !this.socket.bufferedAmount
      ) {
        const index = new Uint8Array(5);
        index[4] = Number(this.cameraLabel);
        new DataView(index.buffer).setUint32(0, this.presented);
        this.socket.send(envelope(5, 0, index));
      }
      this.meeting.publish(ctx, this.cameraLabel);
      this.lastPublished = now;
    }
  };
  private speakNext() {
    if (!this.connected) return;
    if (this.activeAudio) {
      // Only a runner that can keep the same motion and audio clock grants
      // one extension. Retain the text until it confirms consumption.
      if (this.canAppend) {
        const words = this.queue.take(this.finished, this.continuous);
        if (words) {
          this.unconfirmed = words;
          this.canAppend = false;
          this.send(6, encoder.encode(words));
        }
      }
      return;
    }
    // A renderer may finish ahead of the audio clock. Resume from onended
    // instead of accumulating multiple syntheses beyond the frame buffer.
    if (
      this.sources.size &&
      this.playback - this.context.currentTime > (this.continuous ? 2.6 : 1.8)
    )
      return;
    const words =
      this.unconfirmed || this.queue.take(this.finished, this.continuous);
    if (words) {
      this.unconfirmed = "";
      this.activeAudio = true;
      this.expected = 0;
      this.send(2, encoder.encode(words));
    } else if (this.finished && !this.sources.size) this.note();
  }
  private cancelTask(task: string) {
    return api(
      "/chat/conversations/" + this.chat + "/tasks/" + task + "/cancel",
      { method: "POST", keepalive: true },
    ).catch(() => undefined);
  }
  private cancellation: Promise<unknown> = Promise.resolve();
  interrupt() {
    this.generation++;
    this.listening = [];
    this.transcript = [];
    this.queue = new SpeechQueue();
    this.canAppend = false;
    this.unconfirmed = "";
    this.finished = true;
    this.activeAudio = false;
    this.sources.forEach((s) => {
      s.onended = null;
      s.stop();
      s.disconnect();
    });
    this.sources.clear();
    this.frames.splice(0).forEach((f) => f.image.close());
    this.playback = 0;
    this.lastFrame = 0;
    if (this.connected) this.send(3);
    if (this.task) this.cancellation = this.cancelTask(this.task);
    this.task = "";
    if (this.connected) this.note();
  }
  async ask(text: string, search = false) {
    if (!this.valid() || !this.connected || !text.trim()) return;
    this.interrupt();
    const generation = this.generation;
    this.finished = false;
    this.update({
      question: text,
      answer: "",
      webSources: undefined,
      localSources: undefined,
      error: "",
      stage: "Thinking",
    });
    try {
      await this.cancellation;
      if (!this.valid() || generation !== this.generation) return;
      const receipt = await api<{ task_id: string; run: Run }>(
        "/live/sessions/" + this.run + "/ask",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            client_request_id: randomId(),
            text,
            search_query: search ? text : "",
            web_on_request: !search && this.webOnRequest,
          }),
        },
      );
      if (!this.valid() || generation !== this.generation) {
        void this.cancelTask(receipt.task_id);
        return;
      }
      this.task = receipt.task_id;
      while (this.valid() && generation === this.generation) {
        const detail = await pollCall<Detail>(
          "/chat/conversations/" + this.chat,
          () => this.valid() && generation === this.generation,
        );
        if (!detail || !this.valid() || generation !== this.generation) return;
        const { messages } = detail;
        const related = messages.find((m) => m.run_id === receipt.run.id);
        if (
          related &&
          ["failed", "interrupted", "canceled"].includes(related.run_status)
        )
          throw new Error(related.error_message || "Answer interrupted.");
        const msg = messages.find(
          (m) => m.role === "assistant" && m.run_id === receipt.run.id,
        );
        if (msg) {
          if (["failed", "interrupted", "canceled"].includes(msg.run_status))
            throw new Error(msg.error_message || "Answer interrupted.");
          const done = msg.run_status === "succeeded";
          this.update({
            answer: msg.content,
            webSources: msg.metadata?.web_search,
            localSources: msg.metadata?.avatar_sources,
          });
          this.queue.update(msg.content, done);
          if (done) {
            this.task = "";
            this.finished = true;
          }
          this.speakNext();
          if (done) return;
        }
        await sleep(170);
      }
    } catch (e) {
      if (this.valid() && generation === this.generation) {
        this.interrupt();
        this.update({ error: (e as Error).message });
      }
    }
  }
  private cancelRun() {
    if (this.run)
      void api("/runs/" + this.run + "/cancel", {
        method: "POST",
        keepalive: true,
      }).catch(() => undefined);
  }
  stop(error?: string) {
    if (this.stopped) return;
    this.stopped = true;
    this.connected = false;
    clearInterval(this.heartbeat);
    cancelAnimationFrame(this.ticker);
    this.interrupt();
    this.meeting?.close();
    this.socket?.close();
    this.idle?.close();
    this.node?.disconnect();
    this.playbackGain?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    void this.context.close();
    this.cancelRun();
    this.onClose(error);
  }
}
