import { afterEach, expect, it, vi } from "vitest";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import Talk from "./Talk";
import { api } from "../api";

const calls = vi.hoisted(() => ({
  stop: vi.fn(),
  start: vi.fn(),
  label: vi.fn(),
  volume: vi.fn(),
  route: vi.fn<(route: string) => void>(),
  ask: vi.fn(),
  interrupt: vi.fn(),
}));
vi.mock("../api", () => ({ api: vi.fn() }));
vi.mock("../lib/avatar-call", () => ({
  AvatarCall: class {
    constructor(
      _canvas: unknown,
      _language: unknown,
      private changed: (v: unknown) => void,
    ) {}
    unlock() {}
    setCameraLabel = calls.label;
    setVolume = calls.volume;
    start(id: string, version: number, mic: boolean, ...extra: unknown[]) {
      calls.start(id, version, mic, ...extra);
      calls.route.mockImplementation((speakerRoute: string) =>
        this.changed({ speakerRoute }),
      );
      this.changed({ ready: true, runId: "test", stage: "Listening" });
    }
    stop = calls.stop;
    ask = calls.ask;
    interrupt = calls.interrupt;
  },
}));
vi.mock("../components/media/MediaInput", () => ({
  default: (p: { label: string; onChange: (value: string) => void }) => (
    <button onClick={() => p.onChange(p.label)}>{p.label}</button>
  ),
}));
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});
it("requires rights, saves private inputs before calling and keeps direct search separate from ordinary send", async () => {
  const catalog = {
    profiles: [] as unknown[],
    models: [{ id: "small", name: "Local model" }],
  };
  vi.mocked(api).mockImplementation(async (path, options) => {
    if (path === "/live/avatars") return catalog;
    if (path.startsWith("/live/capabilities")) return { available: true };
    if (path.startsWith("/live/avatars/") && options?.method === "PUT") {
      expect(options?.headers).toEqual({ "Content-Type": "application/json" });
      const body = JSON.parse(String(options.body));
      expect(body).toMatchObject({
        name: "Ada",
        authorized: true,
        portrait: "Portrait",
        voice: "Voice sample",
        model: "small",
        web: true,
        role: "reception",
        response_length: "detailed",
        meeting_web: false,
        documents: [{ name: "faq.md", text: "Reception opens at six." }],
        images: false,
      });
      const saved = { version: 1, id: "profile", profile: body };
      catalog.profiles = [saved];
      return saved;
    }
    throw new Error(path);
  });
  const view = render(
    <MemoryRouter>
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <Talk />
      </QueryClientProvider>
    </MemoryRouter>,
  );
  await screen.findByText("Local model");
  const selector = screen.getByRole("combobox", {
    name: "Local language model",
  });
  expect(selector.closest("details")).toBeNull();
  const start = screen.getByRole("button", { name: "Start without mic" });
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Ada" } });
  fireEvent.click(screen.getByText("Portrait"));
  fireEvent.click(screen.getByText("Voice sample"));
  expect((screen.getByLabelText("Role") as HTMLSelectElement).value).toBe(
    "general",
  );
  fireEvent.change(screen.getByLabelText("Role"), {
    target: { value: "reception" },
  });
  fireEvent.change(screen.getByLabelText("Answer length"), {
    target: { value: "detailed" },
  });
  const file = {
    name: "faq.md",
    size: 24,
    arrayBuffer: async () =>
      new TextEncoder().encode("Reception opens at six.").buffer,
  };
  fireEvent.change(screen.getByLabelText(/Add files/), {
    target: { files: [file] },
  });
  await screen.findByText("faq.md");
  fireEvent.click(screen.getByText(/Ask the avatar to use only/));
  expect(
    (screen.getByLabelText(/Allow web searches/) as HTMLInputElement).disabled,
  ).toBe(true);
  fireEvent.click(screen.getByText(/Ask the avatar to use only/));
  fireEvent.click(screen.getByText(/Allow web searches/));
  expect((start as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByText(/I have permission/));
  fireEvent.click(start);
  await waitFor(() =>
    expect(calls.start).toHaveBeenCalledWith("profile", 1, false),
  );
  expect(calls.volume).toHaveBeenCalledWith(200);
  fireEvent.change(screen.getByRole("slider", { name: "Voice volume" }), {
    target: { value: "270" },
  });
  expect(calls.volume).toHaveBeenLastCalledWith(270);
  fireEvent.change(screen.getByLabelText("Message"), {
    target: { value: "Hello" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(calls.ask).toHaveBeenCalledWith("Hello", false);
  expect(screen.queryByText("Create image")).toBeNull();
  fireEvent.click(screen.getByText("Interrupt"));
  expect(calls.interrupt).toHaveBeenCalledOnce();
  view.unmount();
  expect(calls.stop).toHaveBeenCalledOnce();
});

it("keeps ordinary calls separate and starts the meeting with listening paused", async () => {
  const avatar = {
    id: "meeting",
    version: 2,
    profile: {
      name: "Ada",
      authorized: true,
      model: "small",
      language: "auto",
      portrait: "face",
      voice: "sample",
      persona: "",
      knowledge: "",
      pronunciation: "",
      web: true,
      images: true,
    },
  };
  vi.mocked(api).mockImplementation(async (path) => {
    if (path === "/live/avatars")
      return {
        profiles: [avatar],
        models: [{ id: "small", name: "Local model" }],
      };
    if (path.startsWith("/live/capabilities"))
      return { available: true, meeting_camera: "v4l2" };
    throw new Error(path);
  });
  render(
    <MemoryRouter>
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <Talk />
      </QueryClientProvider>
    </MemoryRouter>,
  );
  await screen.findByText("Local model");
  expect(screen.getByText("Start voice call")).toBeTruthy();
  const toggle = () =>
    screen.getByRole("checkbox", {
      name: /AI AVATAR.*on video/,
    }) as HTMLInputElement;
  expect(toggle().checked).toBe(false);
  fireEvent.click(toggle());
  fireEvent.click(screen.getByText("Start meeting"));
  await waitFor(() =>
    expect(calls.start).toHaveBeenCalledWith("meeting", 2, false, true),
  );
  expect(calls.label).toHaveBeenLastCalledWith(true);
  expect(toggle().checked).toBe(true);
  fireEvent.click(toggle());
  expect(calls.label).toHaveBeenLastCalledWith(false);
  expect(calls.start).toHaveBeenCalledTimes(1);
  expect(screen.getByText("Listen to meeting")).toBeTruthy();
  act(() => calls.route("disconnected"));
  expect(screen.getByText(/No audio connection/)).toBeTruthy();
  expect(screen.getByText(/switch to another speaker/)).toBeTruthy();
  act(() => calls.route("connected"));
  expect(screen.queryByText(/No audio connection/)).toBeNull();
  expect(screen.getByText(/Listening is paused/)).toBeTruthy();
  expect(screen.getByText("Listen to meeting")).toBeTruthy();
  act(() => calls.route("unknown"));
  expect(screen.getByText(/Cannot check the meeting speaker/)).toBeTruthy();
  expect(screen.queryByText("Search web")).toBeNull();
  window.history.replaceState(null, "", "/");
});

it("offers a saved portrait or a standalone photo without chat or voice setup", async () => {
  vi.mocked(api).mockImplementation(async (path) => {
    if (path === "/live/avatars")
      return {
        profiles: [
          {
            id: "saved",
            version: 1,
            profile: {
              name: "Ada",
              portrait: "image",
              authorized: true,
              documents: [],
              role: "general",
            },
          },
        ],
        models: [],
      };
    if (path === "/live/capabilities?mode=conversation")
      return { available: false };
    if (path === "/live/capabilities?mode=mic_avatar")
      return { available: true, meeting_camera: "v4l2" };
    throw new Error(path);
  });
  render(
    <MemoryRouter>
      <QueryClientProvider
        client={
          new QueryClient({ defaultOptions: { queries: { retry: false } } })
        }
      >
        <Talk />
      </QueryClientProvider>
    </MemoryRouter>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Video only" }));
  await screen.findByText("Ada");
  const start = screen.getByRole("button", {
    name: "Start avatar camera",
  }) as HTMLButtonElement;
  await waitFor(() => expect(start.disabled).toBe(false));
  expect(screen.queryByText("Voice sample")).toBeNull();
  expect(screen.getByText("Localune Camera")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Avatar"), { target: { value: "" } });
  fireEvent.click(screen.getByText("Portrait"));
  expect(start.disabled).toBe(true);
  fireEvent.click(
    screen.getByLabelText("I have permission to use this portrait."),
  );
  expect(start.disabled).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "AI conversation" }));
  expect(screen.getByText("Voice sample")).toBeTruthy();
});

it("updates microphone availability on reconnect without silently changing the selected device", async () => {
  const devices = Object.assign(new EventTarget(), {
    enumerateDevices: vi.fn().mockResolvedValue([]),
  });
  vi.stubGlobal("navigator", { mediaDevices: devices });
  try {
    vi.mocked(api).mockImplementation(async (path) =>
      path === "/live/avatars"
        ? { profiles: [], models: [] }
        : { available: true, meeting_camera: "v4l2" },
    );
    render(
      <MemoryRouter>
        <QueryClientProvider client={new QueryClient()}>
          <Talk />
        </QueryClientProvider>
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Video only" }));
    await screen.findByText(/No microphone detected/);
    const connect = () => {
      devices.enumerateDevices.mockResolvedValue([
        { kind: "audioinput", label: "Headset", deviceId: "hs" },
      ]);
      devices.dispatchEvent(new Event("devicechange"));
    };
    connect();
    await screen.findByText("Headset");
    const input = screen.getByRole("combobox", {
      name: "Microphone for lip sync",
    }) as HTMLSelectElement;
    fireEvent.change(input, { target: { value: "hs" } });
    devices.enumerateDevices.mockResolvedValue([]);
    devices.dispatchEvent(new Event("devicechange"));
    await screen.findByText(/The selected microphone is unavailable/);
    expect(input.value).toBe("hs");
    connect();
    await screen.findByText("Headset");
    expect(
      screen.queryByText(/The selected microphone is unavailable/),
    ).toBeNull();
    expect(input.value).toBe("hs");
  } finally {
    vi.unstubAllGlobals();
  }
});
