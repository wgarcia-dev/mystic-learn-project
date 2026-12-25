(() => {
  function resize(element) {
    if (!element.matches?.("textarea") || !element.getClientRects().length) return;
    element.style.height = "auto";
    element.style.height = `${element.scrollHeight + 2}px`;
  }
  function refresh() {
    document.querySelectorAll("textarea").forEach(resize);
  }
  document.addEventListener("input", (event) => resize(event.target));
  document.addEventListener("reset", () => requestAnimationFrame(refresh));
  window.addEventListener("resize", refresh);
  window.addEventListener("pageshow", refresh);
  new MutationObserver(refresh).observe(document.documentElement, {
    childList: true,
    subtree: true,
  });
  refresh();
})();
