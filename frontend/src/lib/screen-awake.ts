import { useEffect, useState } from "react";

// Each active consumer owns one sentinel. A paused video cannot release a call.
export function useScreenAwake(active: boolean) {
  useEffect(() => {
    if (!active || !navigator.wakeLock) return;
    let generation = 0;
    let lock: WakeLockSentinel | undefined;
    function clear() {
      generation++;
      void lock?.release().catch(() => {});
      lock = undefined;
    }
    function sync() {
      clear();
      if (document.visibilityState !== "visible") return;
      const request = generation;
      void navigator.wakeLock
        .request("screen")
        .then((granted) => {
          // A permission decision may arrive after navigation, pause or hide.
          if (request !== generation) return granted.release();
          lock = granted;
        })
        .catch(() => {
          // Power saving or browser policy can decline a lock. Keep playing.
        });
    }
    document.addEventListener("visibilitychange", sync);
    window.addEventListener("pagehide", clear);
    window.addEventListener("pageshow", sync);
    sync();
    return () => {
      document.removeEventListener("visibilitychange", sync);
      window.removeEventListener("pagehide", clear);
      window.removeEventListener("pageshow", sync);
      clear();
    };
  }, [active]);
}

export function useVideoScreenAwake() {
  const [watching, setWatching] = useState(false);
  useScreenAwake(watching);
  useEffect(() => {
    if (!navigator.wakeLock) return;
    // Media events do not bubble. Capture also covers players inside dialogs.
    const players = new Set<HTMLVideoElement>();
    const observer = new MutationObserver(sync);
    function sync() {
      for (const player of players) {
        if (!player.isConnected || player.paused || player.ended)
          players.delete(player);
      }
      if (!players.size) observer.disconnect();
      setWatching(players.size > 0);
    }
    function media(event: Event) {
      const player = event.target;
      if (!(player instanceof HTMLVideoElement) || player.srcObject) return;
      if (event.type === "playing") {
        if (!players.size)
          observer.observe(document.body, { childList: true, subtree: true });
        players.add(player);
      } else {
        players.delete(player);
      }
      sync();
    }
    const events = ["playing", "pause", "ended", "emptied", "error"];
    for (const name of events) document.addEventListener(name, media, true);
    return () => {
      observer.disconnect();
      for (const name of events)
        document.removeEventListener(name, media, true);
    };
  }, []);
}
