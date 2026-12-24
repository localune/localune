import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { useScreenAwake, useVideoScreenAwake } from "./screen-awake";

const original = Object.getOwnPropertyDescriptor(navigator, "wakeLock");
function mock(request: ReturnType<typeof vi.fn>) {
  Object.defineProperty(navigator, "wakeLock", {
    configurable: true,
    value: { request },
  });
}
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  if (original) Object.defineProperty(navigator, "wakeLock", original);
  else Reflect.deleteProperty(navigator, "wakeLock");
  document.body.replaceChildren();
});

it("releases a call when hidden, reacquires on return and stops on hangup", async () => {
  const release = vi.fn().mockResolvedValue(undefined);
  const request = vi.fn().mockResolvedValue({ release });
  mock(request);
  const state = vi
    .spyOn(document, "visibilityState", "get")
    .mockReturnValue("visible");
  const hook = renderHook((active) => useScreenAwake(active), {
    initialProps: false,
  });
  expect(request).not.toHaveBeenCalled();
  await act(async () => hook.rerender(true));
  expect(request).toHaveBeenCalledWith("screen");
  state.mockReturnValue("hidden");
  document.dispatchEvent(new Event("visibilitychange"));
  expect(release).toHaveBeenCalledOnce();
  state.mockReturnValue("visible");
  await act(async () => {
    document.dispatchEvent(new Event("visibilitychange"));
  });
  expect(request).toHaveBeenCalledTimes(2);
  hook.rerender(false);
  expect(release).toHaveBeenCalledTimes(2);
});

it("releases a late grant and tolerates power saving denial", async () => {
  const release = vi.fn().mockResolvedValue(undefined);
  const request = vi
    .fn()
    .mockResolvedValueOnce({ release })
    .mockRejectedValueOnce(new Error("denied"));
  mock(request);
  renderHook(() => useScreenAwake(true)).unmount();
  await act(async () => {
    renderHook(() => useScreenAwake(true));
  });
  expect(release).toHaveBeenCalledOnce();
  expect(request).toHaveBeenCalledTimes(2);
});

it("ignores audio and thumbnails, releases on pause, end or removal of the final video", async () => {
  const release = vi.fn().mockResolvedValue(undefined);
  const request = vi.fn().mockResolvedValue({ release });
  mock(request);
  renderHook(useVideoScreenAwake);
  const video = document.createElement("video"),
    other = document.createElement("video"),
    audio = document.createElement("audio");
  document.body.append(video, other, audio);
  for (const player of [video, other])
    Object.defineProperty(player, "paused", { value: false });
  const send = async (player: HTMLElement, event: string) =>
    act(async () => {
      player.dispatchEvent(new Event(event));
    });
  await send(audio, "playing");
  await send(video, "loadedmetadata");
  expect(request).not.toHaveBeenCalled();
  await send(video, "playing");
  await send(other, "playing");
  await send(video, "pause");
  expect(release).not.toHaveBeenCalled();
  await send(other, "ended");
  expect(release).toHaveBeenCalledOnce();
  await send(video, "playing");
  await send(video, "pause");
  expect(release).toHaveBeenCalledTimes(2);
  await send(video, "playing");
  await act(async () => video.remove());
  expect(release).toHaveBeenCalledTimes(3);
});

it("keeps a call awake after pausing a movie", async () => {
  const call = vi.fn().mockResolvedValue(undefined),
    movie = vi.fn().mockResolvedValue(undefined);
  mock(
    vi
      .fn()
      .mockResolvedValueOnce({ release: call })
      .mockResolvedValueOnce({ release: movie }),
  );
  const hook = renderHook(() => {
    useScreenAwake(true);
    useVideoScreenAwake();
  });
  const player = document.createElement("video");
  Object.defineProperty(player, "paused", { value: false });
  document.body.append(player);
  await act(async () => {
    player.dispatchEvent(new Event("playing"));
  });
  await act(async () => {
    player.dispatchEvent(new Event("pause"));
  });
  expect(movie).toHaveBeenCalledOnce();
  expect(call).not.toHaveBeenCalled();
  hook.unmount();
  expect(call).toHaveBeenCalledOnce();
});
