import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Studio, StudioProject } from "./Studio";
import {
  initialDefinition,
  type CreativeProject,
} from "../components/creative/creative-project";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
const base: CreativeProject = {
  ...initialDefinition(),
  id: "project-one",
  name: "Learning studio",
  description: "Stories about practical skills",
  aliases: ["example.org"],
  version: 1,
  created_at: "2026-11-11T10:00:00Z",
  updated_at: "2026-11-11T10:00:00Z",
  archived_at: null,
};

function fixture(
  path: string,
  options: { empty?: boolean; conflict?: boolean; episodes?: unknown[] } = {},
) {
  let project = structuredClone(base);
  const mutations: {
    path: string;
    method: string;
    body: Record<string, unknown>;
  }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: string, init?: RequestInit) => {
      const url = new URL(String(input), "http://localhost");
      const response = (body: unknown, status = 200) =>
        new Response(JSON.stringify(body), {
          status,
          headers: { "Content-Type": "application/json" },
        });
      if (!init?.method || init.method === "GET") {
        if (url.pathname === "/api/studio/episodes")
          return response(options.episodes ?? []);
        if (url.pathname === "/api/chat/model-catalog")
          return response({
            models: [
              {
                model_key: "local-model",
                provider_key: "local-openai-compatible",
                availability: "ready",
                display_name: "Test model",
                location: "local",
                modalities: ["text"],
              },
            ],
            providers: [],
          });
        if (url.pathname === "/api/creative/projects")
          return response(
            options.empty
              ? []
              : url.searchParams.get("archived") === "true"
                ? project.archived_at
                  ? [project]
                  : []
                : project.archived_at
                  ? []
                  : [project],
          );
        if (url.pathname === "/api/creative/projects/project-one")
          return response(project);
        if (
          url.pathname === "/api/creative/sessions" ||
          url.pathname === "/api/studio/materials"
        )
          return response([]);
      }
      const body = JSON.parse(String(init?.body ?? "{}")) as Record<
        string,
        unknown
      >;
      mutations.push({
        path: url.pathname,
        method: init?.method ?? "GET",
        body,
      });
      if (url.pathname === "/api/studio/episodes")
        return response({ id: "pilot" }, 202);
      if (options.conflict && init?.method === "PUT")
        return response(
          { detail: "This creative project changed. Reload before saving." },
          409,
        );
      if (url.pathname.endsWith("/archive")) {
        project = {
          ...project,
          archived_at: body.archived ? "2026-11-11T11:00:00Z" : null,
          version: project.version + 1,
        };
        return response(project);
      }
      project = {
        ...project,
        ...body,
        version: init?.method === "POST" ? 1 : project.version + 1,
      } as CreativeProject;
      return response(project, init?.method === "POST" ? 201 : 200);
    }),
  );
  const cache = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={cache}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/studio" element={<Studio />} />
          <Route
            path="/studio/projects"
            element={<Studio section="projects" />}
          />
          <Route path="/studio/series" element={<Studio section="series" />} />
          <Route path="/studio/new" element={<StudioProject create />} />
          <Route path="/studio/:id" element={<StudioProject />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { mutations };
}

it("creates a project with just a name, then opens its identity without running a workload", async () => {
  const { mutations } = fixture("/studio/new");
  fireEvent.change(screen.getByLabelText("Project name"), {
    target: { value: "A new course" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Create project" }));
  await screen.findByRole("heading", { name: "A new course", level: 1 });
  expect(mutations).toHaveLength(1);
  expect(mutations[0]).toMatchObject({
    path: "/api/creative/projects",
    method: "POST",
    body: {
      name: "A new course",
      defaults: { format: "reel", audio: "voice_music" },
    },
  });
  expect(
    screen.getByRole("link", { name: "Create an image" }).getAttribute("href"),
  ).toContain("project=project-one");
});

it("shows recognizable project cards and makes archived projects accessible", async () => {
  fixture("/studio");
  expect(
    await screen.findByRole("heading", { name: "Materials" }),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("link", { name: "Projects" }));
  const card = await screen.findByRole("link", { name: /Learning studio/ });
  expect(card.getAttribute("href")).toBe("/studio/project-one");
  fireEvent.click(screen.getByRole("button", { name: "Archived" }));
  await screen.findByRole("heading", {
    name: "Your archived projects will stay here",
  });
});

it("saves the complete identity with an optimistic version and confirms the save", async () => {
  const { mutations } = fixture("/studio/project-one");
  await screen.findByLabelText("Tone");
  fireEvent.change(screen.getByLabelText("Tone"), {
    target: { value: "Calm, specific and curious" },
  });
  fireEvent.change(screen.getByLabelText("Brand color 1"), {
    target: { value: "#336699" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save identity" }));
  await screen.findByText("Identity saved");
  expect(mutations).toHaveLength(1);
  expect(mutations[0]).toMatchObject({
    method: "PUT",
    body: {
      expected_version: 1,
      identity: {
        tone: "Calm, specific and curious",
        colors: ["#336699", "#101311", "#F7F8F4"],
      },
    },
  });
});

it("keeps the operator's edits visible when a concurrent save conflicts", async () => {
  fixture("/studio/project-one", { conflict: true });
  await screen.findByLabelText("Tone");
  fireEvent.change(screen.getByLabelText("Tone"), {
    target: { value: "My unsaved direction" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Save identity" }));
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Reload before saving",
  );
  expect((screen.getByLabelText("Tone") as HTMLInputElement).value).toBe(
    "My unsaved direction",
  );
});

it("archives without deletion and can restore the same identity", async () => {
  const { mutations } = fixture("/studio/project-one");
  fireEvent.click(await screen.findByRole("button", { name: "Archive" }));
  await screen.findByRole("button", { name: "Restore project" });
  expect(screen.getByLabelText("Project name").matches(":disabled")).toBe(true);
  expect(screen.queryByRole("button", { name: "Save identity" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Restore project" }));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Save identity" })).toBeTruthy(),
  );
  expect(mutations.map((m) => m.body)).toEqual([
    { expected_version: 1, archived: true },
    { expected_version: 2, archived: false },
  ]);
});

it("offers an intentional empty state with a direct project creation action", async () => {
  fixture("/studio/projects", { empty: true });
  await screen.findByRole("heading", {
    name: "Start with a world of your own",
  });
  expect(
    screen
      .getByRole("link", { name: "Create your first project" })
      .getAttribute("href"),
  ).toBe("/studio/new");
});

it("starts a private pilot only after explicit submission and never opts into a schedule", async () => {
  const { mutations } = fixture("/studio");
  fireEvent.click(
    await screen.findByRole("link", { name: /Documentary series/ }),
  );
  fireEvent.click(await screen.findByRole("button", { name: "New episode" }));
  fireEvent.change(screen.getByLabelText("Series name"), {
    target: { value: "A Second Look" },
  });
  fireEvent.change(screen.getByLabelText(/Public topic for this episode/), {
    target: { value: "Survey 21" },
  });
  expect(
    screen
      .getByRole("checkbox", { name: /Find archive footage/ })
      .hasAttribute("disabled"),
  ).toBe(false);
  const groups = screen.getByRole("checkbox", {
    name: /Include original group scenes/,
  });
  expect((groups as HTMLInputElement).checked).toBe(false);
  fireEvent.click(groups);
  const submit = await screen.findByRole("button", {
    name: "Research and produce",
  });
  await waitFor(() => expect(submit.hasAttribute("disabled")).toBe(false));
  expect(mutations).toEqual([]);
  fireEvent.click(submit);
  await waitFor(() => expect(mutations).toHaveLength(1));
  expect(mutations[0]).toMatchObject({
    path: "/api/studio/episodes",
    method: "POST",
    body: {
      channel: "A Second Look",
      public_topic: "Survey 21",
      archive_groups: true,
      archive: true,
      model: "local-model",
      minutes: 12,
      shorts: 2,
      portrait: null,
      voice: "male",
    },
  });
  expect(mutations[0].body).not.toHaveProperty("schedule");
});

it("keeps the YouTube cover separate from playable cuts, source notes and subtitles", async () => {
  const row = {
    id: "cut",
    status: "succeeded",
    settings: { channel: "Example", minutes: 5, shorts: 1 },
    outputs: ["film", "short", "notes"],
    title: "Example film",
    created_at: "2026-10-10",
    stage: "assembling",
    thumbnail: "cover",
  };
  fixture("/studio", { episodes: [row] });
  fireEvent.click(
    await screen.findByRole("link", { name: /Documentary series/ }),
  );
  const link = await screen.findByRole("link", {
    name: "Download YouTube thumbnail",
  });
  expect(link.getAttribute("href")).toContain("cover");
  expect(
    screen.getAllByRole("link", { name: /English subtitles/ }),
  ).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Full film" })).toBeTruthy();
});
