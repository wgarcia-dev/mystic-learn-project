(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    const overview = document.getElementById("course-overview");
    const toggle = document.getElementById("overview-toggle");
    if (!overview || !toggle || overview.scrollHeight <= overview.clientHeight + 1) return;

    toggle.classList.remove("hidden");
    toggle.setAttribute("aria-controls", "course-overview");
    toggle.setAttribute("aria-expanded", "false");
    toggle.addEventListener("click", function () {
      const expanded = overview.classList.toggle("is-expanded");
      toggle.textContent = expanded ? "Ver menos" : "Ver más";
      toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
    });
  });
})();
