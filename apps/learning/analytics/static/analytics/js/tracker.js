(() => {
  "use strict";
  const root = document.querySelector("[data-learning-lesson]");
  if (!root || !window.crypto?.randomUUID) return;
  const lessonId = Number(root.dataset.learningLesson);
  let progressPercent = 0;
  const csrf = () =>
    document.cookie
      .split("; ")
      .find((item) => item.startsWith("csrftoken="))
      ?.split("=")[1] || "";
  const post = (url, data, { keepalive = false } = {}) =>
    fetch(url, {
      method: "POST",
      credentials: "same-origin",
      keepalive,
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
      body: JSON.stringify(data),
    }).then((response) => response.json());
  let token = null;
  let startPromise = null;
  let lastHeartbeat = Date.now();
  let lastActivity = Date.now();

  const ensureStarted = () => {
    if (token) return Promise.resolve(token);
    if (!startPromise) {
      startPromise = post("/analytics/sessions/start/", { lesson_id: lessonId })
        .then((result) => {
          if (result.success) token = result.data.token;
          return token;
        })
        .finally(() => {
          startPromise = null;
        });
    }
    return startPromise;
  };
  const event = async (kind, position = 0, metadata = {}) => {
    await ensureStarted();
    if (!token) return;
    return post(`/analytics/sessions/${token}/events/`, {
      event_id: crypto.randomUUID(),
      kind,
      position_seconds: Math.max(0, Math.round(position)),
      metadata,
    });
  };
  const markActive = () => {
    const now = Date.now();
    if (now - lastActivity > 30000) lastHeartbeat = now;
    lastActivity = now;
    ensureStarted();
  };
  const beaconEvent = (kind) => {
    if (!token || !navigator.sendBeacon) return;
    const data = new URLSearchParams({
      csrfmiddlewaretoken: csrf(),
      payload: JSON.stringify({
        event_id: crypto.randomUUID(),
        kind,
        position_seconds: 0,
      }),
    });
    navigator.sendBeacon(`/analytics/sessions/${token}/events/`, data);
  };
  ["pointerdown", "keydown", "scroll"].forEach((name) =>
    document.addEventListener(name, markActive, { passive: true, once: false }),
  );
  document.addEventListener("visibilitychange", () => {
    lastHeartbeat = Date.now();
    if (document.visibilityState === "hidden") beaconEvent("pause");
  });

  window.setInterval(() => {
    const now = Date.now();
    if (
      !token ||
      document.visibilityState !== "visible" ||
      now - lastActivity > 30000
    ) {
      lastHeartbeat = now;
      return;
    }
    const elapsed = Math.min(30, Math.round((now - lastHeartbeat) / 1000));
    lastHeartbeat = now;
    post(`/analytics/sessions/${token}/heartbeat/`, {
      elapsed_seconds: elapsed,
      progress_percent: progressPercent,
    });
  }, 15000);

  document.querySelectorAll("video").forEach((video) => {
    video.addEventListener("play", () => {
      markActive();
      event("resume", video.currentTime);
    });
    video.addEventListener("timeupdate", () => {
      if (!video.paused && document.visibilityState === "visible") {
        if (Number.isFinite(video.duration) && video.duration > 0) {
          progressPercent = Math.max(
            progressPercent,
            Math.min(100, (video.currentTime / video.duration) * 100),
          );
        }
        markActive();
      }
    });
    video.addEventListener("pause", () => event("pause", video.currentTime));
    video.addEventListener("seeked", () => event("seek", video.currentTime));
    video.addEventListener("ratechange", () =>
      event("resume", video.currentTime, { playback_rate: video.playbackRate }),
    );
    video.addEventListener("ended", () =>
      event("pause", video.duration, { ended: true }),
    );
  });

  const completionForm = document.querySelector("[data-learning-complete]");
  if (completionForm) {
    let completing = false;
    completionForm.addEventListener("submit", async (submitEvent) => {
      if (completing) return;
      submitEvent.preventDefault();
      completing = true;
      try {
        await event("complete");
      } finally {
        completionForm.submit();
      }
    });
  }

  window.addEventListener("pagehide", () => {
    beaconEvent("abandon");
  });
})();
