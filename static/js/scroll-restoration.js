(() => {
  const key = `mystic-learn:scroll:${location.href}`;
  const navigation = performance.getEntriesByType("navigation")[0];
  window.addEventListener("pagehide", () => {
    try {
      sessionStorage.setItem(key, String(window.scrollY));
    } catch (_) {}
  });
  window.addEventListener("pageshow", (event) => {
    if (event.persisted || navigation?.type !== "reload" || location.hash) return;
    try {
      const position = Number(sessionStorage.getItem(key));
      if (Number.isFinite(position) && position > 0)
        window.scrollTo({ top: position, behavior: "instant" });
    } catch (_) {}
  });
})();
