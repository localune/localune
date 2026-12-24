import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import Workflows from "./Workflows";
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

it("only shows recognized entries with the correct destination, without starting a task", async () => {
  const fetch = vi.fn(async () => ({
    ok: true,
    json: async () => [
      { id: "documentary-series", entry: "studio" },
      { id: "reference-spot", entry: "chat" },
      { id: "podcast-retelling", entry: "studio" },
      { id: "unknown", entry: "chat", path: "https://example.org" },
    ],
  }));
  vi.stubGlobal("fetch", fetch);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/workflows"]}>
        <Workflows />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  expect(
    (
      await screen.findByRole("link", { name: /Documentary series/ })
    ).getAttribute("href"),
  ).toBe("/studio/series");
  expect(screen.queryByText("Retell a podcast")).toBeNull();
  expect(screen.queryByText("Remake a YouTube Short")).toBeNull();
  const ad = screen.getByRole("link", { name: /Make a brand film/ });
  expect(within(ad).getByText("Draft in Chat")).toBeTruthy();
  expect(ad.getAttribute("href")).toBe("/chat?workflow=reference-spot");
  expect(fetch).toHaveBeenCalledTimes(1);
});
