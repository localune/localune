import { describe, expect, it, vi, afterEach } from "vitest";
import {
  SpeechGate,
  voiceCurve,
  SpeechQueue,
  speechPackets,
  envelope,
  phrase,
  pollCall,
} from "./avatar-call";
import source from "./avatar-mic.js?raw";

describe("avatar conversation", () => {
  it("boosts ordinary voice samples while limiting both polarities without gain pumping", () => {
    const curve = voiceCurve();
    expect(curve[2048]).toBe(0);
    expect(curve[2048 + 128]).toBe(0.25);
    expect(curve[2048 - 128]).toBe(-0.25);
    expect(
      curve.every((v, i) => Math.abs(v) < 1 && (i === 0 || v >= curve[i - 1])),
    ).toBe(true);
  });
  it("encodes turn identifiers and rejects playback clock authority from capture", () => {
    const raw = envelope(1, 556, new Uint8Array([112, 108, 0, 1]));
    expect(Array.from(raw)).toEqual([
      65, 86, 84, 82, 1, 1, 0, 0, 2, 44, 0, 0, 0, 0, 0, 0, 0, 0, 112, 108, 0, 1,
    ]);
  });
  it("speaks completed sentences while waiting for the end of the answer", () => {
    expect(phrase("**Cześć!** Jak się", false)).toBe("Cześć!");
    expect(phrase("Unfinished", false)).toBe("");
    expect(phrase("Unfinished", true)).toBe("Unfinished");
    expect(phrase("word ".repeat(90), true).length).toBeLessThanOrEqual(320);
  });
  it("synthesizes short FlashHead answers as a single utterance", () => {
    const reply = "Cześć! Dokąd dzisiaj jedziemy?";
    expect(phrase("Cześć! Dokąd", false, true)).toBe("");
    expect(phrase(reply, true, true)).toBe(reply);
    expect(phrase("a".repeat(320), true, true)).toHaveLength(320);
    expect(phrase("a".repeat(321), false, true)).toHaveLength(320);
    expect(phrase("Cześć! " + "word ".repeat(90), false, true)).toBe("Cześć!");
  });
  it("ignores noise, allows barge-in and sends a single bounded utterance with pre-roll", () => {
    const gate = new SpeechGate();
    const quiet = new Int16Array(320);
    const loud = new Int16Array(320).fill(9500);
    for (let i = 0; i < 60; i++)
      expect(gate.push(quiet, false).start).toBe(false);
    for (let i = 0; i < 4; i++) expect(gate.push(loud, true).start).toBe(false);
    expect(gate.push(loud, true).start).toBe(true);
    for (let i = 0; i < 10; i++) gate.push(loud, false);
    for (let i = 0; i < 31; i++)
      expect(gate.push(quiet, false).ended).toBe(false);
    const result = gate.push(quiet, false);
    expect(result.ended).toBe(true);
    expect(result.utterance?.byteLength).toBe((12 + 10 + 32) * 640);
    expect(gate.push(quiet, false).utterance).toBeUndefined();
    gate.reset();
    for (let i = 0; i < 749; i++)
      expect(gate.push(loud, false).ended).toBe(false);
    for (let i = 0; i < 80; i++)
      expect(gate.push(loud, false).ended).toBe(false);
    for (let i = 0; i < 31; i++) gate.push(quiet, false);
    const long = gate.push(quiet, false).utterance!;
    expect(long.byteLength).toBe(861 * 640);
    const packets = speechPackets(long);
    expect(packets).toHaveLength(2);
    expect(packets.every((x) => x.byteLength <= 480000)).toBe(true);
    expect(packets[1].byteOffset).toBe(packets[0].byteLength);
    expect(packets[0].byteLength + packets[1].byteLength).toBe(long.byteLength);
  });
  it("prefers a sustained pause outside the midpoint over a short drop in speech", () => {
    const pcm = new Int16Array(850 * 320).fill(4000);
    pcm.fill(0, 423 * 320, 427 * 320);
    pcm.fill(100, 192 * 320, 208 * 320);
    const packets = speechPackets(new Uint8Array(pcm.buffer));
    expect(packets.map((p) => p.length / 640)).toEqual([200, 650]);
  });
  it("preserves every frame and the wire limit even for three packets", () => {
    for (const n of [751, 1499, 1500, 1501, 1800]) {
      const pcm = new Int16Array(n * 320).fill(4000);
      pcm.fill(0, 0, 160 * 320);
      const packets = speechPackets(new Uint8Array(pcm.buffer));
      expect(packets).toHaveLength(Math.ceil(n / 750));
      let frames = 0;
      for (const packet of packets) {
        expect(packet.byteOffset).toBe(frames * 640);
        expect(packet.length / 640).toBeGreaterThanOrEqual(150);
        expect(packet.length / 640).toBeLessThanOrEqual(750);
        frames += packet.length / 640;
      }
      expect(frames).toBe(n);
    }
  });
  it("keeps a pause near the middle of a long question and rejects overlong speech as a whole", () => {
    const pcm = new Int16Array(1200 * 320).fill(4000);
    pcm.fill(0, 634 * 320, 638 * 320);
    expect(speechPackets(new Uint8Array(pcm.buffer))[0].length).toBe(636 * 640);
    const gate = new SpeechGate();
    for (let i = 0; i < 2000; i++) gate.push(pcm.subarray(0, 320), false);
    const quiet = new Int16Array(320);
    for (let i = 0; i < 31; i++) gate.push(quiet, false);
    expect(gate.push(quiet, false)).toMatchObject({
      tooLong: true,
      utterance: undefined,
    });
  });
  it.each([44100, 48000])(
    "emits exactly fifty PCM16 packets per second at %i Hz",
    (rate) => {
      const messages: Int16Array[] = [];
      let factory: new () => { process(inputs: Float32Array[][]): boolean };
      class Base {
        port = { postMessage: (v: Int16Array) => messages.push(v) };
      }
      new Function(
        "AudioWorkletProcessor",
        "registerProcessor",
        "sampleRate",
        source,
      )(
        Base,
        (_name: string, impl: typeof factory) => {
          factory = impl;
        },
        rate,
      );
      const mic = new factory!();
      for (let offset = 0; offset < rate; offset += 128)
        mic.process([
          [new Float32Array(Math.min(128, rate - offset)).fill(0.5)],
        ]);
      expect(messages.length).toBe(50);
      expect(messages.every((b) => b.length === 320 && b[0] === 16384)).toBe(
        true,
      );
    },
  );
});

it("saves only bounded mono PCM microphone samples", async () => {
  const { pcmWave } = await import("./voice-sample");
  const data = new DataView(pcmWave(new Float32Array(24000).fill(0.5), 24000));
  expect(data.byteLength).toBe(48044);
  expect(data.getUint32(24, true)).toBe(24000);
  expect(data.getInt16(44, true)).toBe(16384);
  expect(() => pcmWave(new Float32Array(128), 24000)).toThrow();
  expect(() => pcmWave(new Float32Array(24000 * 31), 24000)).toThrow();
});

describe("avatar status reads", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });
  const busy = () => Response.json({ detail: "Busy" }, { status: 503 });

  it("retries a transient read and returns the same session", async () => {
    vi.useFakeTimers();
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(busy())
      .mockResolvedValueOnce(Response.json({ ready: true }));
    vi.stubGlobal("fetch", fetch);
    const read = pollCall("/live/sessions/test", () => true);
    await vi.runAllTimersAsync();
    await expect(read).resolves.toEqual({ ready: true });
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([
      "/api/live/sessions/test",
      "/api/live/sessions/test",
    ]);
  });
  it("stops polling when a call or turn ends", async () => {
    vi.useFakeTimers();
    let active = true;
    const fetch = vi.fn().mockResolvedValueOnce(busy());
    vi.stubGlobal("fetch", fetch);
    const read = pollCall("/chat/conversations/test", () => active);
    active = false;
    await vi.runAllTimersAsync();
    await expect(read).resolves.toBeUndefined();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it("does not retry revoked access", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(Response.json({ detail: "Revoked" }, { status: 403 }));
    vi.stubGlobal("fetch", fetch);
    await expect(pollCall("/live/sessions/test", () => true)).rejects.toThrow(
      "Revoked",
    );
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});

it("starts speaking during generation, coalesces the tail and never reads links", () => {
  const queue = new SpeechQueue();
  const first = "Na recepcji możesz odebrać kartę do pokoju.";
  queue.update(first + " Potem zajrzyj do [in", false);
  expect(queue.take(false, true)).toBe(first);
  expect(queue.take(false, true)).toBe("");
  queue.update(
    first +
      " Potem zajrzyj do [instrukcji](https://example.org/a). Zobacz punkt drugi. [1] https://example.org",
    true,
  );
  expect(queue.take(true, true)).toBe(
    "Potem zajrzyj do instrukcji. Zobacz punkt drugi.",
  );
  expect(queue.take(true, true)).toBe("");
});

it("preserves order in long streamed answers with delayed audio", () => {
  const queue = new SpeechQueue();
  const answer = Array.from(
    { length: 28 },
    (_, index) => "W zdaniu numer " + index + " opowiem o kolejnym szczególe.",
  ).join(" ");
  const parts: string[] = [];
  for (let end = 1; end < answer.length; end += 47) {
    queue.update(answer.slice(0, end), false);
    const part = queue.take(false, true);
    if (part) parts.push(part);
  }
  queue.update(answer, true);
  let part;
  while ((part = queue.take(true, true))) parts.push(part);
  expect(parts.length).toBeGreaterThan(3);
  expect(parts.every((p) => p.length <= 320)).toBe(true);
  expect(parts.join(" ")).toBe(answer);
});

it("prepares a continuation while a short first sentence is still playing", () => {
  const queue = new SpeechQueue();
  const first = "W zeszłą sobotę postanowiliśmy pojechać nad morze.";
  const second =
    "Zanim wyruszyliśmy w drogę, sprawdziliśmy pogodę i przygotowaliśmy kanapki na podróż.";
  queue.update(first + " Zanim", false);
  expect(queue.take(false, true)).toBe(first);
  queue.update(first + " " + second + " Po drodze", false);
  expect(queue.take(false, true)).toBe(second);
  queue.update(first + " " + second + " Po drodze padało.", true);
  expect(queue.take(true, true)).toBe("Po drodze padało.");
  expect(queue.take(true, true)).toBe("");
});
