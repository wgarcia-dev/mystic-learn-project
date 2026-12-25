(() => {
  const DELETE_FORM = "[data-course-delete-form]";
  const COURSE_TITLE = "[data-course-title]";
  const METRICS_ID = "dashboard-metrics";
  const SERIES_ID = "dashboard-series";

  function enqueue(type, message) {
    window.AlertQueue?.enqueue({ type, message });
  }

  function hasContract(payload) {
    return (
      payload &&
      typeof payload.success === "boolean" &&
      typeof payload.message === "string" &&
      payload.errors &&
      typeof payload.errors === "object" &&
      payload.data &&
      typeof payload.data === "object"
    );
  }

  async function postDelete(form) {
    const formData = new FormData(form);
    const csrfToken = formData.get("csrfmiddlewaretoken") || "";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: formData,
        headers: {
          "X-CSRFToken": csrfToken,
          "X-Requested-With": "XMLHttpRequest",
        },
      });

      const payload = await response.json();

      if (!hasContract(payload)) {
        enqueue("error", "La respuesta del servidor no tiene un formato válido.");
        return null;
      }

      enqueue(payload.success ? "success" : "error", payload.message);
      return payload;
    } catch (_error) {
      enqueue("error", "No se pudo completar la operación sobre el curso.");
      return null;
    }
  }

  function handleDelete(form) {
    const name = form.closest("article").querySelector(COURSE_TITLE).textContent.trim();

    const run = async () => {
      const button = form.querySelector("button");
      if (button.disabled) return;
      button.disabled = true;
      try {
        const payload = await postDelete(form);
        if (payload?.success) document.dispatchEvent(new CustomEvent("courses:changed"));
      } finally {
        button.disabled = false;
      }
    };

    if (window.SweetAlertConfig?.confirmDelete) {
      window.SweetAlertConfig.confirmDelete(name, run);
    } else if (window.confirm(`¿Eliminar el curso ${name}?`)) {
      run();
    }
  }

  function initializeCourses() {
    const panel = document.getElementById("admin-courses-panel");
    if (!panel || panel.dataset?.coursesBound === "true") return;
    if (panel.dataset) panel.dataset.coursesBound = "true";

    panel.addEventListener("submit", (event) => {
      const form = event.target.closest(DELETE_FORM);
      if (!form) return;
      event.preventDefault();
      handleDelete(form);
    });
  }

  function readJsonScript(id) {
    const el = document.getElementById(id);

    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (_error) {
      return null;
    }
  }

  function palette() {
    const theme = getComputedStyle(document.body);
    const color = (name) => theme.getPropertyValue(name).trim();
    return {
      void: color("--learn-muted"),
      grid: color("--learn-line"),
      surface: color("--learn-surface"),
      neon: color("--learn-accent"),
      neonFill: "#a9e6c525",
      cyan: color("--campus-aqua"),
      cyanFill: "#91d9d425",
      gold: color("--color-gold-400"),
    };
  }

  function lineConfig(labels, values, colors, border, fill) {
    return {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Mensual",
            data: values,
            borderColor: border,
            backgroundColor: fill,
            fill: true,
            tension: 0.35,
            pointBackgroundColor: border,
            pointRadius: 4,
          },
        ],
      },

      options: {
        responsive: true,
        animation: false,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              title: (items) => items[0]?.label || "",
            },
          },
        },

        scales: {
          x: {
            ticks: { color: colors.void, maxRotation: 45, autoSkip: true },
            grid: { color: colors.grid },
          },

          y: {
            ticks: { color: colors.void, precision: 0 },
            grid: { color: colors.grid },
            beginAtZero: true,
          },
        },
      },
    };
  }

  function doughnutConfig(labels, values, colors, background) {
    return {
      type: "doughnut",
      data: {
        labels,
        datasets: [
          {
            data: values,
            backgroundColor: background,
            borderColor: colors.surface,
            borderWidth: 2,
          },
        ],
      },

      options: {
        responsive: true,
        animation: false,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: colors.void } },
          tooltip: {
            callbacks: {
              label: (item) => `${item.label || ""}: ${item.parsed ?? 0}`,
            },
          },
        },
      },
    };
  }

  const charts = new Map();

  function chart(id, config) {
    const canvas = document.getElementById(id);
    if (!canvas) return;

    charts.get(id)?.destroy();
    charts.set(id, new window.Chart(canvas, config));
  }

  function renderCharts(
    series = readJsonScript(SERIES_ID),
    metrics = readJsonScript(METRICS_ID),
  ) {
    if (!window.Chart || !series) return;
    const colors = palette();
    const month = new Date().toISOString().slice(0, 7);

    for (const [key, id, border, fill] of [
      ["users_by_month", "users-monthly-chart", colors.neon, colors.neonFill],

      [
        "payments_completed_by_month",
        "payments-monthly-chart",
        colors.cyan,
        colors.cyanFill,
      ],
    ]) {
      const rows = series[key]?.length ? series[key] : [{ month, count: 0 }];
      const config = lineConfig(
        rows.map((row) => row.month),
        rows.map((row) => row.count),
        colors,
        border,
        fill,
      );

      config.options.scales.y.suggestedMax = 1;
      chart(id, config);
    }

    const labels = {
      beginner: "Principiante",
      intermediate: "Intermedio",
      advanced: "Avanzado",
    };

    const values = Object.keys(labels).map(
      (level) =>
        (series.courses_by_level || []).find((row) => row.level === level)?.count || 0,
    );

    const config = lineConfig(
      Object.values(labels),
      values,
      colors,
      colors.neon,
      colors.neonFill,
    );
    config.type = "bar";
    config.options.scales.y.suggestedMax = 1;
    chart("courses-level-chart", config);

    if (metrics)
      chart(
        "users-status-chart",
        doughnutConfig(
          ["Activos", "Inactivos"],
          [metrics.active_users_count || 0, metrics.inactive_users_count || 0],
          colors,
          [colors.neon, colors.gold],
        ),
      );
  }

  let refreshVersion = 0;

  async function refreshDashboard() {
    const endpoint = document.querySelector("[data-dashboard-state-url]")?.dataset
      .dashboardStateUrl;
    if (!endpoint) return;
    const version = ++refreshVersion;

    try {
      const response = await fetch(endpoint, { cache: "no-store" });
      const payload = await response.json();

      if (!response.ok || !payload.success || version !== refreshVersion) return;
      const { metrics, series } = payload.data;

      document.querySelectorAll("[data-dashboard-metric]").forEach((element) => {
        const key = element.dataset.dashboardMetric;
        element.textContent =
          key === "total_sales" ? Number(metrics[key]).toFixed(2) : metrics[key];
      });

      const learning = payload.data.learning_metrics;

      if (learning)
        document.querySelectorAll("[data-learning-metric]").forEach((element) => {
          const key = element.dataset.learningMetric;
          const value = learning[key];
          element.textContent =
            value == null || (key.endsWith("rate") && !learning.sample_size)
              ? "Sin muestra"
              : `${value}${key.endsWith("rate") ? "%" : ""}`;
        });

      for (const [id, value] of [
        [METRICS_ID, metrics],
        [SERIES_ID, series],
      ]) {
        const script = document.getElementById(id);
        if (script) script.textContent = JSON.stringify(value);
      }

      renderCharts(series, metrics);
    } catch (_) {
      enqueue(
        "error",
        "No se pudieron actualizar las estadísticas. Intenta recargar el panel.",
      );
    }
  }

  ["courses:changed", "users:changed", "categories:changed"].forEach((name) =>
    document.addEventListener(name, refreshDashboard),
  );

  const panelParams = {
    users: ["user_q", "active_page", "inactive_page"],
    courses: ["course_q", "course_page"],
    categories: ["category_q", "category_page"],
  };

  function initializePanel(panel) {
    const name = panel.dataset.adminPanel;
    const form = panel.querySelector("[data-panel-search]");
    const input = form.querySelector("input");
    const status = panel.querySelector("[data-panel-status]");
    const endpoint = new URL(form.action);
    endpoint.hash = "";

    function panelUrl(source) {
      const url = new URL(endpoint);
      for (const key of panelParams[name]) {
        const value = source.searchParams.get(key);
        if (value) url.searchParams.set(key, value);
      }
      return url;
    }

    let committedUrl = panelUrl(new URL(location.href));
    let pending;

    async function load(url, focusResult = false, announce = true) {
      pending?.controller.abort();
      const request = { url, focusResult, announce, controller: new AbortController() };
      pending = request;
      const previous = panel.querySelector("[data-panel-content]");
      previous.setAttribute("aria-busy", "true");
      if (announce) status.textContent = "Cargando resultados…";

      try {
        const response = await fetch(url, {
          headers: { "X-Dashboard-Panel": name },
          signal: request.controller.signal,
          cache: "no-store",
        });
        if (!response.ok || response.redirected) throw new Error();
        const fragment = new DOMParser().parseFromString(await response.text(), "text/html");
        const results = fragment.querySelector("[data-panel-content]");
        if (!results) throw new Error();
        if (pending !== request) return;

        const restoreFocus = previous.contains(document.activeElement);
        previous.replaceWith(results);
        committedUrl = url;
        panel.dispatchEvent(new CustomEvent("dashboard:results", { bubbles: true }));
        const count = results.dataset.resultCount;
        status.textContent = announce ? `${count} ${count === "1" ? "resultado" : "resultados"}.` : "";
        if (focusResult || restoreFocus) {
          results.tabIndex = -1;
          results.focus();
        }
      } catch (error) {
        if (pending !== request || error.name === "AbortError") return;
        status.textContent = "No se pudo actualizar la lista. Intenta buscar de nuevo.";
      } finally {
        if (pending === request) {
          pending = null;
          previous.removeAttribute("aria-busy");
        }
      }
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const url = new URL(endpoint);
      const value = input.value.trim();
      if (value) url.searchParams.set(input.name, value);
      load(url);
    });

    panel.addEventListener("click", (event) => {
      const link = event.target.closest("a[data-panel-clear], [data-panel-content] nav a");
      if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (link.hasAttribute("data-panel-clear")) {
        input.value = "";
        input.focus();
        load(endpoint);
      } else {
        load(panelUrl(new URL(link.href)), true);
      }
    });

    function refresh() {
      if (pending) load(pending.url, pending.focusResult, pending.announce);
      else load(committedUrl, false, false);
    }

    document.addEventListener(`${name}:changed`, refresh);
    if (name === "users") {
      let detailsRequest = 0;
      const refreshDetails = async () => {
        if (document.hidden || pending) return;
        const request = ++detailsRequest;
        const url = committedUrl;
        const content = panel.querySelector("[data-panel-content]");
        try {
          const response = await fetch(url, {
            headers: { "X-Dashboard-Panel": name },
            cache: "no-store",
          });
          if (!response.ok || response.redirected) return;
          const fragment = new DOMParser().parseFromString(await response.text(), "text/html");
          if (request !== detailsRequest || pending || !content.isConnected) return;
          for (const updated of fragment.querySelectorAll("[data-user-row]")) {
            const current = content.querySelector(`[data-user-id="${CSS.escape(updated.dataset.userId)}"]`);
            for (const selector of ["[data-user-avatar]", "[data-role-email-status]"]) {
              const previous = current?.querySelector(selector);
              const fresh = updated.querySelector(selector);
              if (previous && fresh && !previous.isEqualNode(fresh)) previous.replaceWith(fresh);
            }
          }
        } catch (_) {
          // The server-rendered results remain available when the network is offline.
        }
      };
      document.addEventListener("visibilitychange", refreshDetails);
      window.addEventListener("focus", refreshDetails);
      window.addEventListener("pageshow", (event) => {
        if (event.persisted) refreshDetails();
      });
      let emailCheck;
      document.addEventListener("users:changed", (event) => {
        if (!event.detail?.emailQueued) return;
        clearTimeout(emailCheck);
        emailCheck = setTimeout(refreshDetails, 6000);
      });
    }
    if (name === "courses") {
      document.addEventListener("users:changed", (event) => {
        if (event.detail?.deletedCourses) refresh();
      });
      document.addEventListener("categories:changed", refresh);
    }
  }

  function initialize() {
    initializeCourses();
    document.querySelectorAll("[data-admin-panel]").forEach(initializePanel);
    renderCharts();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  window.AdminDashboard = { initialize, renderCharts, refreshDashboard };
})();
