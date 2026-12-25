/** Utilidades AJAX compartidas para el contrato JSON estable. */
const AjaxUtils = (() => {
  function hasContract(response) {
    return (
      response &&
      typeof response.success === "boolean" &&
      typeof response.message === "string" &&
      response.errors &&
      typeof response.errors === "object" &&
      !Array.isArray(response.errors) &&
      response.data &&
      typeof response.data === "object" &&
      !Array.isArray(response.data)
    );
  }

  function enqueueResponseMessage(response) {
    if (!hasContract(response)) {
      window.AlertQueue?.enqueue({
        type: "error",
        message: "La respuesta del servidor no tiene un formato válido.",
      });
      return false;
    }
    window.AlertQueue?.enqueue({
      type: response.success ? "success" : "error",
      message: response.message,
    });
    return true;
  }

  function enqueueNetworkError(message) {
    window.AlertQueue?.enqueue({ type: "error", message });
  }

  async function request(url, options, onSuccess, onError, fallbackMessage) {
    let response;
    try {
      response = await fetch(url, options);
      response = await response.json();
    } catch (error) {
      console.error("Error:", error);
      enqueueNetworkError(fallbackMessage);
      if (typeof onError === "function") onError(error);
      return undefined;
    }
    if (!enqueueResponseMessage(response)) return undefined;
    if (typeof onSuccess === "function") onSuccess(response);
    return response;
  }

  function post(url, data, onSuccess, onError) {
    const formData = data instanceof FormData ? data : new FormData();
    if (!(data instanceof FormData) && data && typeof data === "object") {
      Object.entries(data).forEach(([key, value]) => formData.append(key, value));
    }
    const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value;
    if (csrfToken) formData.append("csrfmiddlewaretoken", csrfToken);
    return request(
      url,
      {
        method: "POST",
        body: formData,
        headers: {
          "X-CSRFToken": csrfToken || "",
          "X-Requested-With": "XMLHttpRequest",
        },
      },
      onSuccess,
      onError,
      "Ocurrió un error al procesar la solicitud.",
    );
  }

  function get(url, onSuccess, onError) {
    return request(
      url,
      {
        method: "GET",
        headers: { "X-Requested-With": "XMLHttpRequest" },
      },
      onSuccess,
      onError,
      "Ocurrió un error al cargar los datos.",
    );
  }

  return { post, get };
})();

function setupAjaxForms() {
  document.querySelectorAll("form[data-ajax-submit]").forEach((form) => {
    if (form.dataset.ajaxBound === "true") return;
    form.dataset.ajaxBound = "true";
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      const formData = new FormData(this);
      const submitter = event.submitter;
      if (submitter?.name && !formData.has(submitter.name)) {
        formData.append(submitter.name, submitter.value);
      }
      AjaxUtils.post(this.dataset.ajaxSubmit, formData, (response) => {
        if (!response.success) return;
        if (
          this.dataset.ajaxSuccess &&
          typeof window[this.dataset.ajaxSuccess] === "function"
        )
          window[this.dataset.ajaxSuccess](response, this);
        if (this.dataset.ajaxReset !== "false") this.reset();
      });
    });
  });
}

function executeAjaxAction(url, callback) {
  AjaxUtils.post(url, {}, (response) => {
    if (response.success && typeof callback === "function") callback(response);
  });
}

function setupAjaxButtons() {
  document.querySelectorAll("[data-ajax-action]").forEach((button) => {
    if (button.dataset.ajaxBound === "true") return;
    button.dataset.ajaxBound = "true";
    button.addEventListener("click", function (event) {
      event.preventDefault();
      const run = () =>
        executeAjaxAction(this.dataset.ajaxAction, (response) => {
          if (
            this.dataset.ajaxSuccess &&
            typeof window[this.dataset.ajaxSuccess] === "function"
          )
            window[this.dataset.ajaxSuccess](response, this);
        });
      if (this.dataset.ajaxConfirm === "false") run();
      else
        SweetAlertConfig.confirmDelete(this.dataset.ajaxItem || "este elemento", run);
    });
  });
}

function setupAjaxLoad() {
  document.querySelectorAll("[data-ajax-load]").forEach((element) => {
    if (element.dataset.ajaxBound === "true") return;
    element.dataset.ajaxBound = "true";
    AjaxUtils.get(element.dataset.ajaxLoad, (response) => {
      const html = response.data?.html ?? response.html;
      if (html) element.innerHTML = html;
    });
  });
}

function initializeAjaxUtils() {
  setupAjaxForms();
  setupAjaxButtons();
  setupAjaxLoad();
}

if (document.readyState === "loading")
  document.addEventListener("DOMContentLoaded", initializeAjaxUtils, { once: true });
else initializeAjaxUtils();

window.AjaxUtils = AjaxUtils;
