import { emptyOptions, mediaWebAllowed } from "./assistant-options";
import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { useState } from "react";
import type { Run } from "../api";
import AssistantActions, {
  AssistantResults,
  type AssistantOptions,
} from "./AssistantActions";

function chooseAction(key: string) {
  fireEvent.change(screen.getByRole("combobox", { name: "Action" }), {
    target: { value: key },
  });
}

it("selects an installed avatar model in conversation tools and clears it when the action changes", async () => {
  const id = "installed-sonic";
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => ({
      ok: true,
      json: async () =>
        String(input).endsWith("/avatars/models")
          ? { items: [{ id, name: "Portrait model", available: true }] }
          : String(input).includes("/avatars/models/")
            ? { available: true, backend: "sonic", readiness: "ready" }
            : String(input).includes("/artifacts/")
              ? {
                  id: String(input).endsWith("voice") ? "voice" : "portrait",
                  type: String(input).endsWith("voice") ? "audio" : "image",
                  mime_type: String(input).endsWith("voice")
                    ? "audio/wav"
                    : "image/png",
                  original_filename: "Input",
                }
              : [],
    })),
  );
  let current: AssistantOptions;
  function Composer() {
    const [value, setValue] = useState<AssistantOptions>({
      ...emptyOptions,
      action: "avatar.animate",
      image_artifact_ids: ["portrait"],
      audio_artifact_id: "voice",
    });
    current = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <Composer />
    </QueryClientProvider>,
  );
  await screen.findByRole("option", { name: "Portrait model" });
  fireEvent.change(screen.getByLabelText("Avatar model"), {
    target: { value: id },
  });
  expect(current!.avatar_model_id).toBe(id);
  chooseAction("chat");
  expect(current!.avatar_model_id).toBeUndefined();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("keeps ordered image uploads and removes one reference", async () => {
  let next = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({ id: `image-${++next}` }),
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    const [busy, setBusy] = useState(false);
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={busy}
        onUploading={setBusy}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText("Image references"), {
    target: {
      files: [new File(["a"], "person.png"), new File(["b"], "clothing.png")],
    },
  });
  const second = await screen.findByAltText("Reference 2");
  expect(second.getAttribute("src")).toBe("/api/artifacts/image-2/file");
  fireEvent.click(
    screen.getByRole("button", { name: "Remove reference 1 image-1" }),
  );
  expect(screen.getByAltText("Reference 1").getAttribute("src")).toBe(
    "/api/artifacts/image-2/file",
  );
  expect(screen.queryByAltText("Reference 2")).toBeNull();
});

function failedImageResult(
  extra: NonNullable<
    Parameters<typeof AssistantResults>[0]["result"]["steps"]
  > = [],
) {
  return {
    task_status: "failed" as const,
    steps: [
      {
        id: "plan",
        capability: "assistant.orchestrate",
        status: "succeeded",
        summary: "",
        error_message: "",
        location: "local",
      },
      {
        id: "image",
        capability: "image.recompose",
        status: "failed",
        summary: "",
        error_message: "GPU unavailable",
        location: "local",
      },
      ...extra,
    ],
    artifacts: [] as [],
  };
}

function mountResults(
  result: Parameters<typeof AssistantResults>[0]["result"],
  onQueued?: Parameters<typeof AssistantResults>[0]["onQueued"],
) {
  return render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AssistantResults result={result} onQueued={onQueued} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

it("shows a failed child even when planning succeeded", () => {
  mountResults(failedImageResult());
  expect(screen.getByText("GPU unavailable")).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "image.recompose" }).getAttribute("href"),
  ).toBe("/runs/image");
});

it("shows the actual failed prerequisite even when both failures are in the data graph", () => {
  mountResults({
    task_status: "failed",
    data_runs: [
      {
        id: "publisher",
        task_id: "task",
        executor_type: "agent_workflow",
        status: "succeeded",
        parameters: {},
        metadata: {},
      } as unknown as Run,
      {
        id: "generation",
        task_id: "task",
        executor_type: "agent_data_generate",
        status: "failed",
        parameters: {},
        metadata: {},
        error_type: "PrerequisiteFailed",
        error_message: "Required Runs did not succeed: load",
      } as unknown as Run,
      {
        id: "load",
        task_id: "task",
        executor_type: "llama_load",
        status: "failed",
        parameters: {},
        metadata: {},
        error_type: "RuntimeFailed",
        error_message: "Runtime startup diagnostics\nCUDA out of memory",
      } as unknown as Run,
    ],
    steps: [
      {
        id: "generation",
        capability: "agent.data.generate",
        status: "failed",
        error_message: "Required Runs did not succeed: load",
        summary: "",
        location: "local",
      },
      {
        id: "load",
        capability: "runtime.load",
        status: "failed",
        error_message:
          "Runtime startup diagnostics\n" +
          "Native trace ".repeat(80) +
          "\nCUDA out of memory",
        summary: "",
        location: "local",
      },
    ],
  });
  const result = within(
    screen.getByRole("region", { name: "Data analysis result" }),
  );
  expect(result.getByText("failed")).toBeTruthy();
  expect(result.queryByText("succeeded")).toBeNull();
  expect(
    result.getByText(
      "The local model could not start. Open execution details.",
    ),
  ).toBeTruthy();
  expect(result.queryByText(/Native trace/)).toBeNull();
  expect(result.queryByText("Preparing data analysis…")).toBeNull();
  expect(
    result.queryByRole("link", { name: "View progress and Stop" }),
  ).toBeNull();
  expect(
    result
      .getByRole("link", { name: "Execution details" })
      .getAttribute("href"),
  ).toBe("/runs/load");
});

it("retries a failed image step in the conversation without opening the inspector", async () => {
  const queued = vi.fn();
  const fetch = vi.fn(async (path: string, options?: RequestInit) => ({
    ok: true,
    json: async () =>
      options?.method === "POST" && String(path).endsWith("/retry")
        ? { id: "retry-id", status: "queued" }
        : { id: "image", sources: [], derived: [] },
  }));
  vi.stubGlobal("fetch", fetch);
  mountResults(failedImageResult(), queued);
  fireEvent.click(
    screen.getByRole("button", { name: "Retry as a new run image" }),
  );
  await waitFor(() =>
    expect(queued).toHaveBeenCalledWith({
      id: "retry-id",
      status: "queued",
    }),
  );
  expect(fetch).toHaveBeenCalledWith(
    "/api/images/runs/image/retry",
    expect.objectContaining({ method: "POST" }),
  );
  expect(screen.queryByRole("heading", { name: "Run inspector" })).toBeNull();
  expect(screen.queryByRole("link", { name: /Images/ })).toBeNull();
});

it("retains an optional media-language override when the tool panel is reopened without creating work", async () => {
  const fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ enabled: true }),
  }));
  vi.stubGlobal("fetch", fetch);
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output aria-label="Turn settings">{JSON.stringify(value)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    screen.queryByRole("combobox", { name: "Prompt language" }),
  ).toBeNull();
  const panel = screen.getByText("Media prompt language", {
    selector: "summary",
  }).parentElement!;
  fireEvent.click(panel.querySelector("summary")!);
  const select = await screen.findByRole("combobox", {
    name: "Prompt language",
  });
  fireEvent.change(select, { target: { value: "off" } });
  expect(
    JSON.parse(screen.getByLabelText("Turn settings").textContent!)
      .media_translation.mode,
  ).toBe("off");
  fireEvent.click(panel.querySelector("summary")!);
  fireEvent.click(panel.querySelector("summary")!);
  expect(
    (
      (await screen.findByRole("combobox", {
        name: "Prompt language",
      })) as HTMLSelectElement
    ).value,
  ).toBe("off");
  expect(
    fetch.mock.calls.every((call: unknown[]) => call.length < 2 || !call[1]),
  ).toBe(true);
});

it("offers recovery only for the verified current media attempt and keeps failed history inspectable", async () => {
  const queued = vi.fn();
  const fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ id: "next", status: "queued" }),
  }));
  vi.stubGlobal("fetch", fetch);
  const source = failedImageResult();
  const current = {
    id: "current",
    capability: "image.recompose",
    status: "failed",
    summary: "",
    error_message: "GPU busy",
    metadata: {},
    executor_type: "photo_pipe",
  } as Run;
  mountResults(
    {
      ...source,
      steps: source.steps.map((step) => ({
        ...step,
        media_controls: true,
        superseded: step.id === "image",
      })),
      media_runs: [current],
    },
    queued,
  );
  expect(screen.getByText("Earlier attempt")).toBeTruthy();
  expect(
    screen.queryByRole("button", { name: "Retry as a new run image" }),
  ).toBeNull();
  fireEvent.click(
    screen.getByRole("button", { name: "Retry as a new run current" }),
  );
  await waitFor(() => expect(queued).toHaveBeenCalledOnce());
  expect(fetch).toHaveBeenCalledWith(
    "/api/images/runs/current/retry",
    expect.objectContaining({ method: "POST" }),
  );
});

it("does not retry audio, avatars, or an image step that already has a later image run", () => {
  mountResults({
    task_status: "failed",
    steps: [
      {
        id: "speech",
        capability: "audio.speech",
        status: "failed",
        summary: "",
        error_message: "Chatterbox missing",
        location: "local",
      },
      {
        id: "avatar",
        capability: "avatar.animate",
        status: "canceled",
        summary: "",
        error_message: "",
        location: "local",
      },
      {
        id: "image",
        capability: "image.generate",
        status: "failed",
        summary: "",
        error_message: "GPU lost",
        location: "local",
      },
      {
        id: "retry-id",
        capability: "image.generate",
        status: "queued",
        summary: "",
        error_message: "",
        location: "local",
      },
    ],
    artifacts: [],
  });
  expect(
    screen.queryByRole("button", { name: /Retry as a new run/ }),
  ).toBeNull();
});

it("reuses Library images in selection order, reorders them, and attaches a voice without uploads", async () => {
  const fetch = vi.fn(async (path: string) => ({
    ok: true,
    json: async () =>
      path === "/api/artifacts/voice"
        ? {
            id: "voice",
            type: "audio",
            mime_type: "audio/wav",
            original_filename: "Voice.wav",
            metadata: {},
          }
        : path.includes("kind=audio")
          ? [
              {
                id: "voice",
                type: "audio",
                mime_type: "audio/wav",
                original_filename: "Voice.wav",
                metadata: {},
              },
            ]
          : [
              {
                id: "person",
                type: "image",
                mime_type: "image/png",
                original_filename: "Person.png",
                metadata: { width: 512, height: 512 },
              },
              {
                id: "outfit",
                type: "image",
                mime_type: "image/jpeg",
                original_filename: "Outfit.jpg",
                metadata: { width: 512, height: 512 },
              },
            ],
  }));
  vi.stubGlobal("fetch", fetch);
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Images from Library" }));
  fireEvent.click(await screen.findByRole("button", { name: /Outfit\.jpg/ }));
  fireEvent.click(screen.getByRole("button", { name: /Person\.png/ }));
  fireEvent.click(screen.getByRole("button", { name: "Attach 2 files" }));
  expect(screen.getByAltText("Reference 1").getAttribute("src")).toBe(
    "/api/artifacts/outfit/file",
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Move reference 2 person earlier" }),
  );
  expect(screen.getByAltText("Reference 1").getAttribute("src")).toBe(
    "/api/artifacts/person/file",
  );
  fireEvent.click(screen.getByRole("button", { name: "Voice from Library" }));
  fireEvent.click(await screen.findByRole("button", { name: /Voice\.wav/ }));
  fireEvent.click(screen.getByRole("button", { name: "Attach file" }));
  expect(
    screen.getByLabelText("Voice reference preview").getAttribute("src"),
  ).toBe("/api/artifacts/voice/file");
  expect(
    fetch.mock.calls.every(
      ([path]) =>
        path.startsWith("/api/artifacts?") || path === "/api/artifacts/voice",
    ),
  ).toBe(true);
  fireEvent.click(
    screen.getByRole("button", { name: "Remove voice reference" }),
  );
  expect(screen.queryByLabelText("Voice reference preview")).toBeNull();
});

it("stages inline results as next-message inputs and prevents duplicate reuse", async () => {
  const use = vi.fn();
  const artifact = {
    id: "result",
    type: "image",
    mime_type: "image/png",
    original_filename: "result.png",
    metadata: {},
    parent_artifact_ids: [],
    size_bytes: 20,
    created_at: "2026-09-29T00:00:00Z",
    run_id: null,
  };
  const result = { steps: [], artifacts: [artifact] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({ id: artifact.id, sources: [], derived: [] }),
    })),
  );
  const tree = (inputs = emptyOptions) => (
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AssistantResults result={result} inputs={inputs} onUse={use} />
      </MemoryRouter>
    </QueryClientProvider>
  );
  const { rerender } = render(tree());
  await screen.findByRole("button", { name: "Use as image reference" });
  fireEvent.click(
    screen.getByRole("button", { name: "Use as image reference" }),
  );
  expect(use).toHaveBeenCalledWith(artifact);
  rerender(tree({ ...emptyOptions, image_artifact_ids: ["result"] }));
  expect(
    screen
      .getByRole("button", { name: "Added to next message" })
      .hasAttribute("disabled"),
  ).toBe(true);
  expect(
    screen.getByRole("link", { name: "Edit result" }).getAttribute("href"),
  ).toBe("/images?mode=img2img&input=result");

  expect(screen.queryByRole("link", { name: "Recompose result" })).toBeNull();
  expect(
    screen.getByRole("link", { name: "Upscale result" }).getAttribute("href"),
  ).toBe("/images?mode=upscale&input=result");
  expect(
    screen
      .getByRole("link", { name: "Use as portrait result" })
      .getAttribute("href"),
  ).toBe("/avatars?image=result");
});

it("edits Library details on an inline result without queueing a Run", async () => {
  const artifact = {
    id: "result",
    type: "image",
    mime_type: "image/png",
    original_filename: "result.png",
    title: "Result",
    notes: "",
    library_updated_at: "2026-10-11T10:00:00Z",
    metadata: {},
    parent_artifact_ids: [],
    size_bytes: 20,
    created_at: "2026-09-29T00:00:00Z",
    run_id: null,
  };
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    if (init?.method === "PATCH") {
      return {
        ok: true,
        json: async () => ({ ...artifact, title: "Named still" }),
      };
    }
    return {
      ok: true,
      json: async () =>
        String(path).endsWith("/lineage")
          ? { id: artifact.id, sources: [], derived: [] }
          : artifact,
    };
  });
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AssistantResults result={{ steps: [], artifacts: [artifact] }} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  fireEvent.click(
    await screen.findByRole("button", { name: "Edit details result" }),
  );
  fireEvent.change(screen.getByLabelText("Display name"), {
    target: { value: "Named still" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save details" }));
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/artifacts/result",
      expect.objectContaining({
        method: "PATCH",
        body: JSON.stringify({
          expected_updated_at: "2026-10-11T10:00:00Z",
          title: "Named still",
          notes: "",
        }),
      }),
    ),
  );
  expect(
    fetch.mock.calls.every((call) => (call[1]?.method ?? "GET") !== "POST"),
  ).toBe(true);
});

it("stages inline speech into Audio and Avatars without inventing a Run", async () => {
  const spoken = {
    id: "spoken01",
    type: "audio",
    mime_type: "audio/wav",
    original_filename: "line.wav",
    title: "Spoken line",
    metadata: {},
    parent_artifact_ids: [],
    size_bytes: 20,
    created_at: "2026-09-29T00:00:00Z",
    run_id: "speech",
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({ id: spoken.id, sources: [], derived: [] }),
    })),
  );
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AssistantResults
          result={{ steps: [], artifacts: [spoken] }}
          inputs={emptyOptions}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    (
      await screen.findByRole("link", { name: "Use in Audio spoken01" })
    ).getAttribute("href"),
  ).toBe("/audio?input=spoken01&run=speech");
  expect(
    screen
      .getByRole("link", { name: "Use as speech spoken01" })
      .getAttribute("href"),
  ).toBe("/avatars?audio=spoken01");
});

it("shows shared lineage on inline media results without inventing a Run", async () => {
  const portrait = {
    id: "portrait1",
    type: "image",
    mime_type: "image/png",
    original_filename: "portrait.png",
    title: "Portrait",
    metadata: {},
    parent_artifact_ids: [],
    size_bytes: 20,
    created_at: "2026-09-29T00:00:00Z",
    run_id: null,
  };
  const video = {
    ...portrait,
    id: "avatar01",
    type: "video",
    mime_type: "video/mp4",
    original_filename: "avatar.mp4",
    title: "Avatar take",
    parent_artifact_ids: ["portrait1"],
    metadata: { capability: "avatar.animate" },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      expect(init?.method ?? "GET").toBe("GET");
      return {
        ok: true,
        json: async () =>
          String(path).endsWith("/lineage")
            ? { id: video.id, sources: [portrait], derived: [] }
            : video,
      };
    }),
  );
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <AssistantResults result={{ steps: [], artifacts: [video] }} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const source = await screen.findByRole("link", {
    name: "Inspect source Portrait portrait",
  });
  expect(source.getAttribute("href")).toBe("/library/portrait1");
  expect(screen.getByText(/There is no inspectable lineage Run/)).toBeTruthy();
});

it("stages local coding scope without granting Cursor consent", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => [
        {
          id: "project-1",
          name: "AI Station",
          updated_at: "2026-09-29T00:00:00Z",
        },
      ],
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output data-testid="scope">{JSON.stringify(value.coding)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  chooseAction("coding.local");
  const projectList = (
    await screen.findByLabelText("Project project-1")
  ).closest(".project-choice-list") as HTMLElement;
  fireEvent.keyDown(projectList, { key: "Enter" });
  expect(screen.getByText(/Project choices. Use arrow keys/)).toBeTruthy();
  expect(JSON.parse(screen.getByTestId("scope").textContent!)).toMatchObject({
    files: [],
    explore: true,
    external_ai: false,
  });
  expect(
    screen.getByText(/Public URLs in the task are fetched automatically/),
  ).toBeTruthy();
  fireEvent.click(
    screen.getByRole("checkbox", {
      name: "Let Local AI find the relevant files",
    }),
  );
  fireEvent.change(screen.getByLabelText("Selected files"), {
    target: { value: "README.md\nsrc/app.py" },
  });
  expect(JSON.parse(screen.getByTestId("scope").textContent!)).toEqual({
    project_id: "project-1",
    expected_updated_at: "2026-09-29T00:00:00Z",
    files: ["README.md", "src/app.py"],
    external_ai: false,
    model: "auto",
  });
  expect(
    (
      screen.getByRole("checkbox", {
        name: "Let Local AI find the relevant files",
      }) as HTMLInputElement
    ).checked,
  ).toBe(false);
  expect(
    (
      screen.getByRole("radio", {
        name: /Off — ask me first/,
      }) as HTMLInputElement
    ).checked,
  ).toBe(true);
  const repairList = screen
    .getByLabelText("Repair 0")
    .closest(".repair-choice-list") as HTMLElement;
  fireEvent.keyDown(repairList, { key: "End" });
  fireEvent.keyDown(repairList, { key: "Enter" });
  expect(
    JSON.parse(screen.getByTestId("scope").textContent!).max_repair_attempts,
  ).toBe(2);
  chooseAction("coding.cursor");
  expect(screen.getByTestId("scope").textContent).toBe("null");
  fireEvent.click(screen.getByRole("checkbox", { name: /Allow sending/ }));
  expect(JSON.parse(screen.getByTestId("scope").textContent!).external_ai).toBe(
    true,
  );
  expect(
    JSON.parse(screen.getByTestId("scope").textContent!).max_repair_attempts,
  ).toBeUndefined();
  chooseAction("coding.codex");
  expect(screen.getByTestId("scope").textContent).toBe("null");
  fireEvent.click(screen.getByRole("checkbox", { name: /Allow sending/ }));
  expect(JSON.parse(screen.getByTestId("scope").textContent!).executor).toBe(
    "codex",
  );
  chooseAction("coding.local");
  expect(JSON.parse(screen.getByTestId("scope").textContent!).external_ai).toBe(
    false,
  );
});

it("selects a native Cursor model without sending", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => ({
      ok: true,
      json: async () =>
        String(path).includes("/coding/models/")
          ? {
              models: [{ id: "available-model", name: "Available model" }],
              notice: "",
            }
          : [
              {
                id: "project-1",
                name: "AI Station",
                updated_at: "2026-09-29T00:00:00Z",
              },
            ],
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <form
        onSubmit={(event) => {
          event.preventDefault();
          throw new Error("form submitted");
        }}
      >
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output data-testid="scope">{JSON.stringify(value.coding)}</output>
        <button type="submit">Send</button>
      </form>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  chooseAction("coding.cursor");
  fireEvent.keyDown(
    (await screen.findByLabelText("Project project-1")).closest(
      ".project-choice-list",
    ) as HTMLElement,
    { key: "Enter" },
  );
  await screen.findByLabelText("Model available-model");
  expect(
    (
      screen
        .getByLabelText("Model auto")
        .querySelector("input") as HTMLInputElement
    ).checked,
  ).toBe(true);
  fireEvent.click(
    screen
      .getByLabelText("Model available-model")
      .querySelector("input") as HTMLElement,
  );
  fireEvent.click(screen.getByRole("checkbox", { name: /Allow sending/ }));
  expect(JSON.parse(screen.getByTestId("scope").textContent!)).toMatchObject({
    model: "available-model",
    explore: true,
    files: [],
  });
  const list = screen
    .getByLabelText("Model auto")
    .closest(".coding-model-choice-list") as HTMLElement;
  fireEvent.keyDown(list, { key: "Home" });
  fireEvent.keyDown(list, { key: "Enter" });
  expect(
    JSON.parse(screen.getByTestId("scope").textContent!).model,
  ).toBeUndefined();
  expect(screen.getByText(/Model choices. Use arrow keys/)).toBeTruthy();
});

it("enables Cursor automatic file discovery without sending", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => [
        {
          id: "project-1",
          name: "AI Station",
          updated_at: "2026-09-29T00:00:00Z",
        },
      ],
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output data-testid="scope">{JSON.stringify(value.coding)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  chooseAction("coding.cursor");
  fireEvent.keyDown(
    (await screen.findByLabelText("Project project-1")).closest(
      ".project-choice-list",
    ) as HTMLElement,
    { key: "Enter" },
  );
  expect(
    screen.getByRole("checkbox", {
      name: "Let the agent find the relevant files",
    }),
  ).toBeTruthy();
  expect(screen.queryByLabelText("Selected files")).toBeNull();
  fireEvent.click(screen.getByRole("checkbox", { name: /Allow sending/ }));
  expect(JSON.parse(screen.getByTestId("scope").textContent!)).toMatchObject({
    files: [],
    explore: true,
    external_ai: true,
  });
  fireEvent.click(
    screen.getByRole("checkbox", {
      name: "Let the agent find the relevant files",
    }),
  );
  expect(screen.getByTestId("scope").textContent).toBe("null");
  expect(screen.getByLabelText("Selected files")).toBeTruthy();
});

it("requires an in-conversation proposal and review before commit action is ready", async () => {
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
          sources={[
            {
              id: "proposal",
              executor_type: "local_proposal",
              status: "succeeded",
              summary: "Update app.py",
              capability: "coding.local",
              metadata: {
                coding_review: {
                  files: [{ path: "app.py", diff: "+x", insertions: 1 }],
                },
              },
            } as never,
          ]}
        />
        <output data-testid="commit">{JSON.stringify(value.commit)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("coding.commit");
  expect(screen.getByTestId("commit").textContent).toBe("null");
  const proposalList = screen
    .getByLabelText("Proposal proposal")
    .closest(".proposal-choice-list") as HTMLElement;
  fireEvent.keyDown(proposalList, { key: "Enter" });
  expect(
    screen.getByText(/There is no inspectable proposal-selection Run/),
  ).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Commit message"), {
    target: { value: "Accept reviewed edits" },
  });
  expect(screen.getByTestId("commit").textContent).toBe("null");
  fireEvent.click(
    screen.getByRole("checkbox", {
      name: "I reviewed the diff and validation results.",
    }),
  );
  expect(JSON.parse(screen.getByTestId("commit").textContent!)).toEqual({
    source_run_id: "proposal",
    message: "Accept reviewed edits",
    reviewed: true,
  });
});

it("renders review and commit controls from conversation coding runs", () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <AssistantResults
          result={{
            task_status: "succeeded",
            steps: [
              {
                id: "proposal",
                capability: "coding.local",
                status: "succeeded",
                summary: "Update app.py",
                error_message: "",
                location: "local",
              },
            ],
            artifacts: [],
            coding_runs: [
              {
                id: "proposal",
                status: "succeeded",
                summary: "Update app.py",
                executor_type: "local_proposal",
                project_id: "project-1",
                metadata: {
                  coding_review: {
                    branch: "ai/task",
                    files: [
                      {
                        path: "app.py",
                        diff: "+print(1)",
                        insertions: 1,
                        deletions: 0,
                      },
                    ],
                  },
                },
              } as never,
            ],
          }}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(screen.getByText("Changes awaiting review")).toBeTruthy();
  expect(
    screen.getByRole("button", { name: "Commit reviewed changes" }),
  ).toBeTruthy();
  expect(
    screen
      .getByRole("link", { name: "Inspect project project-1" })
      .getAttribute("href"),
  ).toBe("/projects/project-1");
  expect(
    screen
      .getByRole("link", { name: "View tagged Runs project-1" })
      .getAttribute("href"),
  ).toBe("/runs?project_id=project-1");
});

it("opens tagged Runs from conversation coding results without starting a Run", () => {
  const fetch = vi.fn(async (path: string) => ({
    ok: true,
    json: async () => (path.includes("/api/") ? [] : []),
  }));
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <AssistantResults
          result={{
            task_status: "succeeded",
            steps: [
              {
                id: "proposal",
                capability: "coding.local",
                status: "succeeded",
                summary: "Update app.py",
                error_message: "",
                location: "local",
              },
            ],
            artifacts: [],
            coding_runs: [
              {
                id: "proposal",
                status: "succeeded",
                summary: "Update app.py",
                executor_type: "local_proposal",
                project_id: "project-1",
                metadata: {
                  coding_review: {
                    branch: "ai/task",
                    files: [{ path: "app.py", diff: "+x", insertions: 1 }],
                  },
                },
              } as never,
            ],
          }}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    screen
      .getByRole("link", { name: "Inspect project project-1" })
      .getAttribute("href"),
  ).toBe("/projects/project-1");
  expect(
    screen
      .getByRole("link", { name: "View tagged Runs project-1" })
      .getAttribute("href"),
  ).toBe("/runs?project_id=project-1");
  expect(screen.queryByRole("button", { name: /Enable/i })).toBeNull();
  expect(screen.queryByRole("button", { name: /Run now/i })).toBeNull();
  expect(
    fetch.mock.calls.every(
      (call) => !String(call[0]).includes("/coding/cursor"),
    ),
  ).toBe(true);
  expect(
    fetch.mock.calls.every((call) => !String(call[0]).includes("/messages")),
  ).toBe(true);
});

it("requires an explicit GGUF before a load action is ready", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => ({
      ok: true,
      json: async () =>
        String(path).includes("/llama")
          ? {
              models: [{ id: "gguf-1", name: "models · assistant.gguf" }],
              instances: [],
            }
          : { gpus: [{ index: 0, name: "GPU 0" }] },
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output data-testid="load">{JSON.stringify(value.load)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("runtime.load");
  expect(screen.getByTestId("load").textContent).toBe("null");
  const ggufList = (await screen.findByLabelText("GGUF gguf-1")).closest(
    ".gguf-choice-list",
  ) as HTMLElement;
  fireEvent.keyDown(ggufList, { key: "Enter" });
  expect(screen.getByText(/Local model choices. Use arrow keys/)).toBeTruthy();
  expect(JSON.parse(screen.getByTestId("load").textContent!)).toMatchObject({
    model_file_id: "gguf-1",
    context_size: 4096,
  });
});

it("selects an owned runtime without listing external servers", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({
        models: [],
        instances: [
          {
            id: "owned",
            name: "27B",
            status: "ready",
            ownership: "managed",
          },
          {
            id: "ext",
            name: "Ollama",
            status: "ready",
            ownership: "external",
          },
          {
            id: "dead",
            name: "Stopped",
            status: "stopped",
            ownership: "managed",
          },
        ],
      }),
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output data-testid="stop">{JSON.stringify(value.stop)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("runtime.stop");
  const runtimeList = (await screen.findByLabelText("Runtime owned")).closest(
    ".runtime-choice-list",
  ) as HTMLElement;
  expect(screen.queryByLabelText("Runtime ext")).toBeNull();
  expect(screen.queryByLabelText("Runtime dead")).toBeNull();
  fireEvent.keyDown(runtimeList, { key: "Enter" });
  expect(
    screen.getByText(/Localune runtime choices. Use arrow keys/),
  ).toBeTruthy();
  expect(JSON.parse(screen.getByTestId("stop").textContent!)).toEqual({
    instance_id: "owned",
  });
});

it("moves through image references with arrow keys without inventing a Run", async () => {
  let uploaded = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({ id: `image-${++uploaded}` }),
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText("Image references"), {
    target: {
      files: [new File(["a"], "person.png"), new File(["b"], "clothing.png")],
    },
  });
  const first = await screen.findByLabelText("Image reference 1 image-1");
  const second = screen.getByLabelText("Image reference 2 image-2");
  expect(first.tabIndex).toBe(0);
  expect(second.tabIndex).toBe(-1);
  expect(screen.getByText(/Image references. Use arrow keys/)).toBeTruthy();
  fireEvent.keyDown(
    first.closest(".assistant-reference-strip") as HTMLElement,
    { key: "ArrowRight" },
  );
  expect(second.tabIndex).toBe(0);
  expect(document.activeElement).toBe(second);
  expect(
    screen.getByRole("button", { name: "Remove reference 2 image-2" }).tabIndex,
  ).toBe(0);
  fireEvent.keyDown(
    second.closest(".assistant-reference-strip") as HTMLElement,
    { key: "Enter" },
  );
  expect(screen.getByLabelText("Image reference 2 image-2")).toBeTruthy();
  fireEvent.keyDown(
    second.closest(".assistant-reference-strip") as HTMLElement,
    { key: "Home" },
  );
  expect(first.tabIndex).toBe(0);
});

it("clears media scope and hides irrelevant upload controls for workstation inspection", () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => [] })),
  );
  function Composer() {
    const [value, setValue] = useState<AssistantOptions>({
      ...emptyOptions,
      image_artifact_ids: ["portrait"],
      audio_artifact_id: "voice",
    });
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output>{JSON.stringify(value)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("system.inspect");
  expect(screen.queryByRole("button", { name: "Add images" })).toBeNull();
  expect(
    screen.queryByRole("button", { name: /Add voice|Replace voice/ }),
  ).toBeNull();
  expect(screen.queryByAltText("Reference 1")).toBeNull();
  const options = JSON.parse(screen.getByRole("status").textContent ?? "{}");
  expect(options.image_artifact_ids).toEqual([]);
  expect(options.audio_artifact_id).toBeNull();
  expect(options.coding).toBeNull();
});

it("shows a completed project and selects local continuation without enqueueing", () => {
  const project = {
    id: "project-new",
    name: "Weather Station",
    updated_at: "2026-10-14T07:00:00Z",
  };
  const onProject = vi.fn();
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(
    <MemoryRouter>
      <AssistantResults
        result={{
          steps: [],
          task_status: "succeeded",
          created_projects: [project],
        }}
        onProject={onProject}
      />
    </MemoryRouter>,
  );
  expect(
    screen.getByRole("link", { name: "Open project" }).getAttribute("href"),
  ).toBe("/projects/project-new");
  expect(
    screen
      .getByRole("link", { name: "Open Coding workspace" })
      .getAttribute("href"),
  ).toBe("/coding?project=project-new");
  fireEvent.click(
    screen.getByRole("button", { name: "Continue here with Local AI" }),
  );
  expect(onProject).toHaveBeenCalledWith(project);
  expect(fetch).not.toHaveBeenCalled();
});

it("selects a GitHub repository without launching a refresh or sharing credentials", async () => {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      expect(init?.method ?? "GET").toBe("GET");
      calls.push(path);
      return {
        ok: true,
        json: async () =>
          path.endsWith("/connectors")
            ? [
                {
                  id: "repo-id",
                  kind: "github",
                  name: "Our project",
                  repository: "owner/repo",
                  enabled: true,
                  updated_at: "2026-10-15T12:00:00Z",
                },
              ]
            : [],
      };
    }),
  );
  let chosen: AssistantOptions | undefined;
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <AssistantActions
        value={value}
        onChange={(next) => {
          chosen = next;
          setValue(next);
        }}
        busy={false}
        onUploading={() => {}}
        allowWork={false}
      />
    );
  }
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  chooseAction("github.inspect");
  await screen.findByRole("option", { name: "Our project · owner/repo" });
  fireEvent.change(
    screen.getByRole("combobox", { name: "GitHub repository" }),
    { target: { value: "repo-id" } },
  );
  expect(chosen?.github).toEqual({
    connector_id: "repo-id",
    expected_updated_at: "2026-10-15T12:00:00Z",
  });
  expect(screen.queryByRole("button", { name: "Add images" })).toBeNull();
  expect(calls.some((path) => path.endsWith("/check"))).toBe(false);
  chooseAction("chat");
  expect(chosen?.github).toBeUndefined();
});

it("shows the immutable GitHub result for this task without a live connector query", () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <AssistantResults
          result={{
            steps: [],
            artifacts: [
              {
                id: "github-file",
                type: "json",
                mime_type: "application/json",
                original_filename: "github-overview.json",
                metadata: {},
                parent_artifact_ids: [],
                size_bytes: 20,
                created_at: "2026-10-15T12:00:00Z",
                run_id: "github-run",
              },
            ],
            github_snapshots: [
              {
                run_id: "github-run",
                repository: "owner/repo",
                artifact_id: "github-file",
                captured_at: "2026-10-15T12:00:00Z",
                issues: [
                  {
                    number: 7,
                    title: "Add search",
                    url: "https://github.com/owner/repo/issues/7",
                  },
                ],
                pull_requests: [],
              },
            ],
          }}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    screen.getByRole("region", { name: "GitHub result owner/repo" }),
  ).toBeTruthy();
  expect(
    screen.getByRole("link", { name: "#7 Add search" }).getAttribute("href"),
  ).toBe("https://github.com/owner/repo/issues/7");
  expect(
    screen.getAllByRole("link", { name: "Download snapshot" }),
  ).toHaveLength(1);
  expect(screen.queryByText("github-overview.json")).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
});

it("accepts an M4A recording in Auto without a voice-cloning setup", async () => {
  const fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ id: "recording-id" }),
  }));
  vi.stubGlobal("fetch", fetch);
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output>{JSON.stringify(value)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  expect(screen.getByRole("button", { name: "Add recording" })).toBeTruthy();
  const input = screen.getByLabelText(
    "Recording · WAV, MP3, M4A, Ogg, WebM or FLAC",
  );
  expect(input.getAttribute("accept")).toContain(".m4a");
  fireEvent.change(input, {
    target: {
      files: [new File(["audio"], "meeting.m4a", { type: "audio/mp4" })],
    },
  });
  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toContain("recording-id"),
  );
  expect(fetch).toHaveBeenCalledWith(
    "/api/audio/transcription/uploads",
    expect.objectContaining({ method: "POST" }),
  );
  expect(
    screen.getByRole("button", { name: "Replace recording" }),
  ).toBeTruthy();
});

it("keeps the recording and clears incompatible references when choosing an audio question", () => {
  function Composer() {
    const [value, setValue] = useState<AssistantOptions>({
      ...emptyOptions,
      image_artifact_ids: ["portrait"],
      audio_artifact_id: "recording-id",
      speech_text: "Read aloud",
    });
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={false}
          onUploading={() => {}}
        />
        <output>{JSON.stringify(value)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("audio.analyze");
  const options = JSON.parse(screen.getByRole("status").textContent ?? "{}");
  expect(options.action).toBe("audio.analyze");
  expect(options.audio_artifact_id).toBe("recording-id");
  expect(options.image_artifact_ids).toEqual([]);
  expect(options.speech_text).toBeNull();
  expect(screen.queryByAltText("Reference 1")).toBeNull();
  expect(
    screen.getByLabelText("Recording · WAV, MP3, M4A, Ogg, WebM or FLAC"),
  ).toBeTruthy();
});

it("keeps microphone Finish enabled while the rest of the composer is busy", async () => {
  const stop = vi.fn();
  class Recorder {
    static isTypeSupported = () => true;
    state = "inactive";
    mimeType = "audio/webm";
    ondataavailable?: (event: { data: Blob }) => void;
    onstop?: () => void;
    start() {
      this.state = "recording";
    }
    stop() {
      this.state = "inactive";
      this.ondataavailable?.({ data: new Blob(["audio"]) });
      this.onstop?.();
    }
  }
  vi.stubGlobal("MediaRecorder", Recorder);
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: async () => ({ getTracks: () => [{ stop }] }),
    },
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({
      ok: true,
      json: async () => ({ id: "captured-id" }),
    })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    const [busy, setBusy] = useState(false);
    return (
      <>
        <AssistantActions
          value={value}
          onChange={setValue}
          busy={busy}
          onUploading={setBusy}
        />
        <output>{JSON.stringify(value)}</output>
      </>
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
  const finish = await screen.findByRole("button", {
    name: "Finish recording",
  });
  expect(finish.closest("fieldset[disabled]")).toBeNull();
  expect(
    screen.getByRole("combobox", { name: "Action" }).hasAttribute("disabled"),
  ).toBe(true);
  fireEvent.click(finish);
  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toContain("captured-id"),
  );
  expect(stop).toHaveBeenCalled();
});

it("keeps completed Vision execution and source previews behind explicit disclosure", async () => {
  const image = {
    id: "source",
    type: "image",
    mime_type: "image/png",
    original_filename: "Source.png",
    metadata: {},
    parent_artifact_ids: [],
    size_bytes: 129,
    created_at: "2026-10-23T12:00:00Z",
    run_id: null,
  };
  const description = {
    ...image,
    id: "description",
    type: "markdown",
    mime_type: "text/markdown",
    original_filename: "image-description.md",
    metadata: { operation: "image.describe" },
    parent_artifact_ids: [image.id],
    run_id: "vision",
  };
  const fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ id: description.id, sources: [image], derived: [] }),
  }));
  vi.stubGlobal("fetch", fetch);
  mountResults({
    task_status: "succeeded",
    steps: [
      {
        id: "vision",
        capability: "chat.vision",
        status: "succeeded",
        summary: "",
        error_message: "",
        location: "local",
      },
    ],
    artifacts: [description],
  });
  expect(
    screen
      .getByRole("link", { name: "image-description.md" })
      .getAttribute("href"),
  ).toBe("/library/description");
  expect(
    screen
      .getByText("Execution details", { selector: "summary" })
      .closest("details")?.open,
  ).toBe(false);
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("Image sources", { selector: "summary" }));
  const source = await screen.findByRole("link", {
    name: "Inspect source Source.png source",
  });
  expect(source.getAttribute("href")).toBe("/library/source");
  expect(fetch).toHaveBeenCalledWith(
    "/api/artifacts/description/lineage",
    undefined,
  );
});

it("keeps failed Vision errors and inspection actions visible", () => {
  mountResults({
    task_status: "failed",
    steps: [
      {
        id: "vision",
        capability: "chat.vision",
        status: "failed",
        summary: "",
        error_message: "Image source changed. Attach it again.",
        location: "local",
      },
    ],
    artifacts: [],
  });
  expect(
    screen.getByText("Image source changed. Attach it again."),
  ).toBeTruthy();
  expect(
    screen.queryByText("Execution details", { selector: "summary" }),
  ).toBeNull();
});

it("links a fresh task from stopped untranslatable media without offering duplicate retries", () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => ({}) })),
  );
  mountResults({
    ...failedImageResult(),
    steps: failedImageResult().steps.map((step) => ({
      ...step,
      media_controls: true,
    })),
    media_runs: [
      {
        id: "image",
        project_id: null,
        task_id: "stopped-task",
        parent_run_id: null,
        capability: "image.generate",
        execution_target: "host",
        created_at: "2026-10-27T12:00:00Z",
        started_at: null,
        finished_at: null,
        actual_gpu: null,
        requested_gpu: "auto",
        parameters: {},
        effective_permissions: [],
        summary: "",
        error_type: "",
        error_message: "",
        worker_id: null,
        status: "canceled",
        executor_type: "photo_pipe",
        metadata: {
          fresh_media_retry: { run_id: "fresh-image", task_id: "fresh-task" },
        },
      } satisfies Run,
    ],
  });
  expect(
    screen
      .getByRole("link", { name: "Open new attempt →" })
      .getAttribute("href"),
  ).toBe("/runs/fresh-image");
  expect(
    screen.queryByRole("button", { name: /Retry as a new run/ }),
  ).toBeNull();
});

it("shows the actual queued model dependency in the conversation result", () => {
  mountResults({
    task_status: "queued",
    steps: [],
    data_runs: [
      {
        id: "publisher",
        task_id: "task",
        executor_type: "agent_workflow",
        status: "running",
        parameters: {},
        metadata: {},
      } as Run,
      {
        id: "load",
        task_id: "task",
        executor_type: "llama_load",
        status: "queued",
        parameters: {},
        metadata: {},
        resource_wait: {
          run_id: "load",
          reason: "gpu",
          checked_at: "2026-10-27T14:00:00Z",
          required_mib: 0,
          available_mib: 24000,
          reserved_mib: 0,
          headroom_mib: 1024,
        },
      } as Run,
    ],
  });
  const data = within(
    screen.getByRole("region", { name: "Data analysis result" }),
  );
  expect(data.getByText("queued")).toBeTruthy();
  expect(data.getByText("Waiting for an available GPU")).toBeTruthy();
  expect(data.queryByText("Preparing data analysis…")).toBeNull();
  expect(
    data
      .getByRole("link", { name: "Inspect waiting Run" })
      .getAttribute("href"),
  ).toBe("/runs/load");
});

it("opens a completed sound mix in its exact saved film editor", () => {
  mountResults({
    steps: [],
    task_status: "succeeded",
    sound_edits: [{ session_id: "private-mix", run_id: "render" }],
  });
  expect(
    screen.getByRole("link", { name: "Edit sound mix" }).getAttribute("href"),
  ).toBe("/video?mode=edit&session=private-mix");
});

it("adds described audio to a new film and clears it when switching actions", async () => {
  let saved = emptyOptions;
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => [] })),
  );
  function Composer() {
    const [value, setValue] = useState(emptyOptions);
    saved = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  chooseAction("video.generate");
  fireEvent.click(
    screen.getByRole("checkbox", { name: "Add sound to this film" }),
  );
  fireEvent.change(
    screen.getByRole("textbox", { name: "New film sound description" }),
    { target: { value: "Rain in the forest" } },
  );
  expect(saved.effects?.prompt).toBe("Rain in the forest");
  expect(saved.effects?.video_artifact_id).toBeNull();
  expect(saved.effects?.preview_mode).toBe("mix");
  expect(screen.queryByText("Source film")).toBeNull();
  chooseAction("chat");
  expect(saved.effects).toBeFalsy();
  expect(
    screen.queryByRole("textbox", { name: "New film sound description" }),
  ).toBeNull();
});

it("keeps film sound results compact and labels the WAV as effects rather than speech", () => {
  mountResults({
    task_status: "succeeded",
    steps: [
      {
        id: "stem",
        capability: "audio.effects",
        status: "succeeded",
        summary: "",
        error_message: "",
        location: "local",
      },
    ],
    artifacts: [
      {
        id: "film",
        type: "video",
        mime_type: "video/mp4",
        original_filename: "film.mp4",
        size_bytes: 20,
        parent_artifact_ids: [],
        metadata: {},
        created_at: "2026-10-30T00:00:00Z",
        run_id: "preview",
      },
      {
        id: "stem",
        type: "audio",
        mime_type: "audio/wav",
        original_filename: "effects.wav",
        size_bytes: 20,
        parent_artifact_ids: [],
        metadata: {},
        created_at: "2026-10-30T00:00:00Z",
        run_id: "stem",
      },
    ],
    sound_edits: [{ session_id: "mix", run_id: "preview" }],
  });
  expect(screen.getByLabelText("Film with sound").getAttribute("src")).toBe(
    "/api/artifacts/film/file",
  );
  expect(
    screen.getByLabelText("Generated sound effects").getAttribute("src"),
  ).toBe("/api/artifacts/stem/file");
  expect(
    screen
      .getByRole("link", { name: "Download effects WAV" })
      .getAttribute("href"),
  ).toBe("/api/artifacts/stem/file");
  expect(screen.queryByText("Use as voice reference")).toBeNull();
  expect(screen.queryByText("Lineage")).toBeNull();
});

it("does not keep an old failure alert after a sound retry succeeded", () => {
  mountResults({
    task_status: "succeeded",
    steps: [
      {
        id: "old",
        capability: "audio.effects",
        status: "failed",
        summary: "",
        error_message: "Old inspected attempt",
        location: "local",
      },
    ],
  });
  expect(screen.queryByRole("alert")).toBeNull();
});

it("clears old scene timings when a new film changes back to a short preview", () => {
  let saved: AssistantOptions = {
    ...emptyOptions,
    action: "video.generate",
    media: { duration_seconds: 15, composition_mode: "continuous" },
    effects: {
      video_artifact_id: null,
      prompt: "Rain",
      cues: [{ start_frame: 0, end_frame: 360, prompt: "Thunder" }],
    },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: true, json: async () => [] })),
  );
  function Composer() {
    const [value, setValue] = useState(saved);
    saved = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Composer />
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByRole("combobox", { name: "Video length" }), {
    target: { value: "preview" },
  });
  expect(saved.media).toBeNull();
  expect(saved.effects?.cues).toEqual([]);
  expect(saved.effects?.prompt).toBe("Rain");
});

it("selects an installed conversation speech model and clears it when changing action", async () => {
  const id = "cf567bf6-cd46-4102-992a-e7913c404f06";
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => ({
      ok: true,
      json: async () =>
        path === "/api/audio/models"
          ? { items: [{ id, name: "Studio voice", available: true }] }
          : path.includes("/artifacts/")
            ? {
                id: "voice",
                type: "audio",
                mime_type: "audio/wav",
                original_filename: "voice.wav",
              }
            : [],
    })),
  );
  let current: AssistantOptions;
  function Composer() {
    const [value, setValue] = useState<AssistantOptions>({
      ...emptyOptions,
      action: "audio.speech",
      audio_artifact_id: "voice",
    });
    current = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <Composer />
    </QueryClientProvider>,
  );
  await screen.findByRole("option", { name: "Studio voice" });
  fireEvent.change(screen.getByLabelText("Speech model"), {
    target: { value: id },
  });
  expect(current!.speech_model_id).toBe(id);
  chooseAction("audio.transcribe");
  expect(current!.speech_model_id).toBeUndefined();
});

it("keeps ordinary controller replies free of tool panels", () => {
  mountResults({
    controller_steps: [
      {
        index: 1,
        tool: "chat.reply",
        reason: "Answer",
        status: "succeeded",
        run_id: "reply",
        sources: [],
        result: {},
      },
    ],
  });
  expect(screen.queryByRole("region", { name: "Task activity" })).toBeNull();
});

it("shows ordered observed tool results and inspection links in one activity panel", () => {
  mountResults({
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        reason: "Research the requested design",
        status: "succeeded",
        run_id: "search",
        sources: [
          { url: "https://example.com/design", title: "Design source" },
        ],
        result: {},
      },
      {
        index: 2,
        tool: "image.recompose",
        reason: "Use the previous result in a new composition",
        status: "running",
        run_id: "image",
        sources: [],
        result: {},
      },
    ],
  });
  const panel = screen.getByRole("region", { name: "Task activity" });
  expect(within(panel).getByText("Search the web")).toBeTruthy();
  expect(within(panel).getByText("Image · Edit")).toBeTruthy();
  expect(
    within(panel)
      .getByRole("link", { name: "Design source" })
      .getAttribute("href"),
  ).toBe("https://example.com/design");
  expect(
    within(panel)
      .getAllByRole("link", { name: "Inspect" })
      .map((link) => link.getAttribute("href")),
  ).toEqual(["/runs/search", "/runs/image"]);
});

it("opens a conversation Studio material during production and plays only the final film", () => {
  const result = {
    controller_steps: [
      {
        index: 1,
        tool: "studio.produce",
        reason: "Produce the requested branded film",
        status: "succeeded",
        run_id: "studio-wrapper",
        sources: [],
        result: {
          studio_material_id: "material-1",
          studio_revision_id: "revision-1",
          steps: [],
          artifacts: [
            {
              id: "final-film",
              type: "video",
              mime_type: "video/mp4",
              relative_path: "artifacts/final.mp4",
              original_filename: "film.mp4",
              title: "A complete film",
              metadata: {},
              parent_artifact_ids: [],
              size_bytes: 100,
              created_at: "2026-11-11T00:00:00Z",
              run_id: "render-1",
            },
          ],
        },
      },
    ],
  };
  const mounted = mountResults(result);
  expect(
    screen.getByRole("link", { name: "Open in Studio" }).getAttribute("href"),
  ).toBe("/studio/materials/material-1?revision=revision-1");
  expect(
    screen.getByLabelText("Generated Studio film").getAttribute("src"),
  ).toBe("/api/artifacts/final-film/file");
  expect(screen.queryByLabelText("Generated speech")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Task activity/ }));
  expect(screen.getAllByLabelText("Generated Studio film")).toHaveLength(1);
  mounted.unmount();
  mountResults({
    controller_steps: [
      {
        ...result.controller_steps[0],
        status: "running",
        result: { studio_material_id: "material-1", steps: [], artifacts: [] },
      },
    ],
  });
  expect(screen.getByRole("link", { name: "Open in Studio" })).toBeTruthy();
  expect(screen.queryByLabelText("Generated Studio film")).toBeNull();
});

it("shows an imported reference as an owned Library image inside its tool step", () => {
  mountResults({
    controller_steps: [
      {
        index: 1,
        tool: "web.image_import",
        reason: "Save the chosen reference",
        status: "succeeded",
        run_id: "import",
        sources: [
          {
            url: "https://photos.example.com/photo.jpg",
            title: "Original source",
          },
        ],
        result: {
          steps: [],
          artifacts: [
            {
              id: "reference",
              type: "image",
              mime_type: "image/png",
              original_filename: "web-reference.png",
              metadata: {
                reference_only: true,
                source_url: "https://photos.example.com/photo.jpg",
              },
              parent_artifact_ids: [],
              size_bytes: 100,
              created_at: "2026-11-12T12:00:00Z",
              run_id: "import",
            },
          ],
        },
      },
    ],
  });
  fireEvent.click(screen.getByRole("button", { name: /Task activity/ }));
  expect(screen.getByText("Save image references")).toBeTruthy();
  expect(screen.getByText("Reference image · saved to Library")).toBeTruthy();
  expect(
    screen
      .getByRole("img", { name: "Imported image reference" })
      .getAttribute("src"),
  ).toBe("/api/artifacts/reference/file");
  expect(
    screen.getByRole("link", { name: "Original source" }).getAttribute("href"),
  ).toBe("https://photos.example.com/photo.jpg");
});

it("keeps the portrait and voice while attaching and removing a source film", async () => {
  const fetch = vi.fn(async (path: string) => ({
    ok: true,
    json: async () =>
      path.endsWith("/video/uploads")
        ? { id: "clip" }
        : path.includes("/artifacts/")
          ? {
              id: path.split("/").at(-1),
              original_filename: "Source",
              type: "video",
              mime_type: "video/mp4",
            }
          : [],
  }));
  vi.stubGlobal("fetch", fetch);
  let current: AssistantOptions;
  function Composer() {
    const [value, setValue] = useState({
      ...emptyOptions,
      image_artifact_ids: ["portrait"],
      audio_artifact_id: "voice",
    } as AssistantOptions);
    current = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  fireEvent.change(screen.getByLabelText(/Source video · MP4/), {
    target: { files: [new File(["film"], "clip.mp4", { type: "video/mp4" })] },
  });
  await screen.findByRole("button", { name: "Remove source video" });
  expect(current!).toMatchObject({
    action: "auto",
    source_video_id: "clip",
    image_artifact_ids: ["portrait"],
    audio_artifact_id: "voice",
  });
  expect(mediaWebAllowed(current!, "https://example.org/")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Remove source video" }));
  expect(current!.source_video_id).toBeUndefined();
  expect(mediaWebAllowed(current!, "animate my recording")).toBe(false);
  expect(mediaWebAllowed(current!, "Retell https://example.org/video")).toBe(
    true,
  );
});

it("keeps the podcast source separate from the selected narrator", async () => {
  const fetch = vi.fn(async (path: string) => ({
    ok: true,
    json: async () =>
      path.includes("/audio/podcast/uploads")
        ? { id: "clip" }
        : path.includes("/artifacts/")
          ? {
              id: path.split("/").at(-1),
              original_filename: "Source",
              type: "video",
              mime_type: "video/mp4",
            }
          : [],
  }));
  vi.stubGlobal("fetch", fetch);
  let current: AssistantOptions;
  function Composer() {
    const [value, setValue] = useState({
      ...emptyOptions,

      audio_artifact_id: "voice",
    } as AssistantOptions);
    current = value;
    return (
      <AssistantActions
        value={value}
        onChange={setValue}
        busy={false}
        onUploading={() => {}}
      />
    );
  }
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Composer />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(mediaWebAllowed(current!, "Retell https://example.org/talk.mp3")).toBe(
    true,
  );
  fireEvent.change(screen.getByLabelText(/Podcast source · MP3/), {
    target: {
      files: [new File(["episode"], "talk.mp3", { type: "audio/mpeg" })],
    },
  });
  await screen.findByRole("button", { name: "Remove podcast" });
  expect(current!).toMatchObject({
    action: "auto",
    source_podcast_id: "clip",
    audio_artifact_id: "voice",
  });
  expect(mediaWebAllowed(current!, "https://example.org/")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Remove podcast" }));
  expect(current!.source_podcast_id).toBeUndefined();
  expect(current!.audio_artifact_id).toBe("voice");
});

it("keeps unique web evidence visible after activity collapses without remote image requests", () => {
  const source = {
    url: "https://studio.example.com/",
    title: "Glass studio",
    snippet: "Hand-blown glass",
    preview: "/9j/AAAA",
    origin: "page" as const,
  };
  mountResults({
    task_status: "succeeded",
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        status: "succeeded",
        run_id: "s1",
        reason: "Research",
        search: { query: "Studio", partial: false },
        sources: [
          source,
          {
            ...source,
            url: "https://two.example.com/",
            title: "Exhibition",
            preview: "https://img.example.com/pixel",
          },
        ],
        result: {},
      },
      {
        index: 2,
        tool: "web.read",
        status: "succeeded",
        run_id: "s2",
        reason: "Read",
        sources: [source],
        result: {},
      },
    ],
  });
  const panel = screen.getByRole("region", { name: "Web sources" });
  expect(within(panel).getAllByRole("link")).toHaveLength(2);
  expect(panel.querySelectorAll("img")).toHaveLength(1);
  expect(panel.querySelector("img")?.getAttribute("src")).toBe(
    "data:image/jpeg;base64,/9j/AAAA",
  );
  expect(within(panel).getByText("Studio")).toBeTruthy();
  expect(within(panel).getAllByText("Hand-blown glass")).toHaveLength(2);
  expect(
    screen
      .getByRole("button", { name: /Task activity/ })
      .getAttribute("aria-expanded"),
  ).toBe("false");
});

it("shows a transparent search miss without fabricating a card", () => {
  mountResults({
    task_status: "succeeded",
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        status: "succeeded",
        run_id: "no-hit",
        reason: "Research",
        search: { query: "Glass", partial: true },
        sources: [],
        result: {},
      },
    ],
  });
  const panel = screen.getByRole("region", { name: "Web sources" });
  expect(within(panel).getByText(/No matching pages/)).toBeTruthy();
  expect(within(panel).getByText(/incomplete results/)).toBeTruthy();
  expect(within(panel).queryAllByRole("link")).toHaveLength(0);
});

it("distinguishes a search outage from a query without matching results", () => {
  mountResults({
    task_status: "succeeded",
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        status: "succeeded",
        run_id: "offline",
        reason: "Research",
        search: {
          query: "Glass",
          pages_read: 0,
          partial: false,
          unavailable: "provider",
        },
        sources: [],
        result: {},
      },
    ],
  });
  const panel = screen.getByRole("region", { name: "Web sources" });
  expect(within(panel).getByText(/Search service unavailable/)).toBeTruthy();
  expect(within(panel).queryByText(/No matching pages/)).toBeNull();
});

it("shows the running search query before there are results", () => {
  mountResults({
    task_status: "running",
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        status: "running",
        run_id: "r1",
        reason: "Check public sources",
        search: { query: "Glass furnace", partial: false },
        sources: [],
        result: {},
      },
    ],
  });
  const status = screen
    .getByText("Searching the web")
    .closest('[role="status"]')!;
  expect(status.textContent).toContain("Glass furnace");
  expect(screen.queryByText(/No matching pages/)).toBeNull();
});

it("shows source review and the selected supporting passage", () => {
  mountResults({
    task_status: "running",
    controller_steps: [
      {
        index: 1,
        tool: "web.search",
        status: "succeeded",
        run_id: "r1",
        reason: "Check public sources",
        search: { query: "Glass furnace", partial: false },
        sources: [
          {
            url: "https://example.org",
            title: "Glass furnace",
            passage: "Glass is made with heat.",
          },
        ],
        result: {},
      },
    ],
  });
  expect(screen.getByText("Reviewing search results")).toBeTruthy();
  expect(screen.getByText("Selected passage")).toBeTruthy();
  expect(screen.getByText(/Glass is made with heat/)).toBeTruthy();
});

it("keeps the web switch available in Auto for an image with a supplied link", () => {
  const logo = { ...emptyOptions, image_artifact_ids: ["logo"] };
  expect(mediaWebAllowed(logo, "Study https://example.org/ref")).toBe(true);
  expect(mediaWebAllowed(logo, "Describe the mark")).toBe(false);
  expect(
    mediaWebAllowed({ ...logo, action: "chat" }, "https://example.org/ref"),
  ).toBe(false);
});
