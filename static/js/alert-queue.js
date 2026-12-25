(() => {
  if (window.AlertQueue) return;

  const DEFAULT_TIMEOUT = 4500;
  const TYPES = {
    success: { title: "Operación completada", path: "m7 12 3 3 7-7" },
    error: { title: "No se pudo completar", path: "m9 9 6 6m0-6-6 6" },
    warning: { title: "Atención", path: "M12 7v6m0 3h.01" },
    info: { title: "Información", path: "M12 11v6m0-10h.01" },
  };
  const queue = [];
  let active = null;
  let initialized = false;

  function icon(path, circled = true) {
    const namespace = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(namespace, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    const shape = document.createElementNS(namespace, "path");
    shape.setAttribute("d", `${circled ? "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z " : ""}${path}`);
    svg.append(shape);
    return svg;
  }

  function container() {
    let element = document.getElementById("alert-queue");
    if (element) return element;
    element = document.createElement("div");
    element.id = "alert-queue";
    element.tabIndex = -1;
    document.body.append(element);
    return element;
  }

  function announce(alert) {
    const region = document.querySelector(`[data-alert-announcer="${alert.type === "error" ? "error" : "status"}"]`);
    if (!region) return;
    region.textContent = "";
    requestAnimationFrame(() => {
      if (active?.alert === alert) region.textContent = `${TYPES[alert.type].title}. ${alert.message}`;
    });
  }

  function emit(name, alert) {
    document.dispatchEvent(
      new CustomEvent(`alertqueue:${name}`, { detail: { ...alert } }),
    );
  }

  function clearTimer(state) {
    if (state.timer) window.clearTimeout(state.timer);
    state.timer = null;
  }

  function schedule(state) {
    clearTimer(state);
    if (active !== state || state.pauseReasons.size) return;
    if (state.alert.timeout === 0) return;
    if (state.remaining <= 0) {
      dismiss(state, "timeout");
      return;
    }
    state.startedAt = Date.now();
    state.timer = window.setTimeout(() => dismiss(state, "timeout"), state.remaining);
  }

  function pause(state, reason) {
    if (active !== state || state.pauseReasons.has(reason)) return;
    const wasRunning = state.pauseReasons.size === 0;
    state.pauseReasons.add(reason);
    if (!wasRunning) return;
    if (state.timer)
      state.remaining = Math.max(0, state.remaining - (Date.now() - state.startedAt));
    clearTimer(state);
  }

  function resume(state, reason) {
    if (active !== state) return;
    state.pauseReasons.delete(reason);
    if (state.pauseReasons.size) return;
    schedule(state);
  }

  function dismiss(state, reason) {
    if (active !== state) return;
    clearTimer(state);
    active = null;
    const focusedInside = state.element.contains(document.activeElement);
    state.element.remove();
    if (focusedInside) {
      if (
        state.previousFocus?.isConnected &&
        typeof state.previousFocus.focus === "function"
      )
        state.previousFocus.focus();
      else container().focus();
    }
    emit("hidden", { ...state.alert, reason });
    showNext();
  }

  function showNext() {
    if (active || !queue.length || !document.body) return;
    const alert = queue.shift();
    const element = document.createElement("div");
    const copy = document.createElement("div");
    const title = document.createElement("p");
    const message = document.createElement("p");
    const close = document.createElement("button");
    const state = {
      alert,
      element,
      timer: null,
      remaining: alert.timeout,
      startedAt: 0,
      pauseReasons: new Set(),
      previousFocus: document.activeElement,
    };

    element.className = "app-toast";
    element.dataset.tone = alert.type;
    title.className = "app-toast__title";
    title.textContent = TYPES[alert.type].title;
    copy.className = "app-toast__copy";
    copy.append(title, message);
    message.setAttribute("data-alert-queue-message", "");
    message.textContent = alert.message;
    close.type = "button";
    close.className = "app-toast__close";
    close.setAttribute("aria-label", "Cerrar alerta");
    close.append(icon("m7 7 10 10m0-10L7 17", false));
    close.addEventListener("click", () => dismiss(state, "manual"));
    element.addEventListener("focusin", () => pause(state, "focus"));
    element.addEventListener("focusout", (event) => {
      if (!element.contains(event.relatedTarget)) resume(state, "focus");
    });
    element.addEventListener("pointerenter", () => pause(state, "pointer"));
    element.addEventListener("pointerleave", () => resume(state, "pointer"));
    element.append(icon(TYPES[alert.type].path), copy, close);
    container().append(element);
    active = state;
    announce(alert);
    emit("shown", alert);
    if (active === state) schedule(state);
  }

  function enqueue({ type = "info", message = "", timeout = DEFAULT_TIMEOUT } = {}) {
    const normalizedTimeout = Number(timeout);
    const text = String(message).trim();
    if (!text) return;
    queue.push({
      type: Object.hasOwn(TYPES, type) ? type : "info",
      message: text,
      timeout: Number.isFinite(normalizedTimeout)
        ? Math.max(0, normalizedTimeout)
        : DEFAULT_TIMEOUT,
    });
    showNext();
  }

  function consumeDjangoMessages() {
    const source = document.getElementById("django-alert-messages");
    if (!source) return;
    try {
      const messages = JSON.parse(source.textContent);
      if (Array.isArray(messages)) messages.forEach(enqueue);
    } catch (error) {
      console.warn("No se pudieron cargar las alertas del servidor.", error);
    }
    source.remove();
  }

  function initialize() {
    if (initialized) return;
    initialized = true;
    consumeDjangoMessages();
    showNext();
  }

  window.AlertQueue = { enqueue };
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  else initialize();
})();
