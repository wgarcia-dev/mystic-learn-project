(() => {
  "use strict";
  document.addEventListener("DOMContentLoaded", () => {
    const source = document.getElementById("course-chart-data");
    if (!source || typeof Chart === "undefined") return;
    let data;
    try {
      data = JSON.parse(source.textContent);
    } catch (_) {
      return;
    }
    const completion = document.getElementById("completion-chart");
    const modules = document.getElementById("module-funnel-chart");
    const lessons = document.getElementById("lesson-chart");
    const timeline = document.getElementById("timeline-chart");
    if (!completion || !modules || !lessons || !timeline) return;
    const theme = getComputedStyle(document.body);
    const color = (name) => theme.getPropertyValue(name).trim();
    const labels = { color: color("--learn-muted") };
    const series = {
      green: color("--learn-accent"),
      teal: color("--campus-aqua"),
      ochre: color("--color-gold-400"),
      violet: color("--color-magenta-400"),
    };
    new Chart(completion, {
      type: "doughnut",
      data: {
        labels: ["Completaron", "En progreso"],
        datasets: [{ data: data.completion, backgroundColor: [series.green, series.teal], borderColor: color("--learn-surface") }],
      },
      options: { responsive: true, animation: false, plugins: { legend: { labels } } },
    });
    new Chart(modules, {
      type: "bar",
      data: {
        labels: data.module_labels,
        datasets: [
          { label: "Iniciaron", data: data.module_started, backgroundColor: series.teal },
          {
            label: "Completaron",
            data: data.module_completed,
            backgroundColor: series.green,
          },
        ],
      },
      options: {
        responsive: true,
        animation: false,
        scales: {
          x: { ticks: labels },
          y: { beginAtZero: true, ticks: { ...labels, precision: 0 } },
        },
        plugins: { legend: { labels } },
      },
    });
    const container = document.getElementById("lesson-chart-container");
    container.style.height = `${Math.max(288, data.lesson_labels.length * 44)}px`;
    new Chart(lessons, {
      type: "bar",
      data: {
        labels: data.lesson_labels,
        datasets: [
          {
            label: "Segundos activos promedio",
            data: data.lesson_average_seconds,
            backgroundColor: series.teal,
            xAxisID: "seconds",
          },
          {
            label: "Abandonos",
            data: data.lesson_abandonment,
            backgroundColor: series.ochre,
            xAxisID: "sessions",
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        animation: false,
        maintainAspectRatio: false,
        scales: {
          seconds: { beginAtZero: true, position: "bottom", ticks: labels },
          sessions: {
            beginAtZero: true,
            position: "top",
            grid: { drawOnChartArea: false },
            ticks: { ...labels, precision: 0 },
          },
          y: { ticks: { ...labels, autoSkip: false } },
        },
        plugins: { legend: { labels } },
      },
    });
    new Chart(timeline, {
      type: "line",
      data: {
        labels: data.timeline_labels,
        datasets: [
          {
            label: "Sesiones",
            data: data.timeline_sessions,
            borderColor: series.violet,
            backgroundColor: "rgba(211, 190, 255, 0.16)",
            fill: true,
            tension: 0.25,
          },
        ],
      },
      options: {
        responsive: true,
        animation: false,
        scales: {
          x: { ticks: labels },
          y: { beginAtZero: true, ticks: { ...labels, precision: 0 } },
        },
        plugins: { legend: { labels } },
      },
    });
  });
})();
