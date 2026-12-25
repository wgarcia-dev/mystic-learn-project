(() => {
  const FORM_SELECTOR = "form[data-user-form], #user-create-form";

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

  async function submitUserForm(form, submitter) {
    const isDelete = Object.prototype.hasOwnProperty.call(form.dataset, "deleteUser");
    const formData = new FormData(form);
    for (const hint of form.querySelectorAll("[data-field-error]")) {
      const field = form.elements.namedItem(hint.dataset.fieldError);
      field?.removeAttribute("aria-invalid");
      if (field) field.setAttribute("aria-describedby", (field.getAttribute("aria-describedby") || "").split(" ").filter(id => id && id !== hint.id).join(" "));
      hint.remove();
    }

    if (
      Object.prototype.hasOwnProperty.call(form.dataset, "userStatus") &&
      formData.get("active") === "false"
    ) {
      const result = await window.Swal.fire({
        title: "Desactivar cuenta",
        input: "textarea",
        inputLabel: "Motivo que recibirá por correo",
        showCancelButton: true,
        confirmButtonText: "Desactivar",
        cancelButtonText: "Cancelar",
        inputValidator: (value) =>
          value?.trim().length >= 10 && value.trim().length <= 1000
            ? undefined
            : "Escribe entre 10 y 1000 caracteres.",
      });

      if (!result.isConfirmed) return;
      formData.set("reason", result.value.trim());
    }

    if (isDelete) {
      const username = form.dataset.username || "";
      const reason = await window.SweetAlertConfig?.confirmUserDelete?.(username);
      if (!reason) return;

      formData.set("reason", reason);
      formData.set("confirmation", username);
    }

    if (submitter) submitter.disabled = true;

    try {
      const csrfToken = formData.get("csrfmiddlewaretoken") || "";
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
        return;
      }

      if (!payload.success && form.id === "user-create-form") {
        let firstInvalid;
        for (const [name, messages] of Object.entries(payload.errors)) {
          const field = form.elements.namedItem(name);
          if (!field || !Array.isArray(messages) || !messages.length) continue;
          const hint = document.createElement("p");
          hint.id = field.id + "-error";
          hint.dataset.fieldError = name;
          hint.className = "academy-field-error";
          hint.textContent = messages.map(message => message.message ?? message).join(" ");
          field.after(hint);
          field.setAttribute("aria-invalid", "true");
          field.setAttribute("aria-describedby", [field.getAttribute("aria-describedby"), hint.id].filter(Boolean).join(" "));
          firstInvalid ??= field;
        }
        if (firstInvalid) { firstInvalid.focus(); return; }
      }
      enqueue(
        payload.success
          ? payload.data.changed === false
            ? "info"
            : "success"
          : "error",
        payload.message,
      );

      if (!payload.success || payload.data.changed === false) return;

      if (form.id === "user-create-form") form.reset();
      document.dispatchEvent(new CustomEvent("users:changed", {
        detail: {
          deletedCourses: Boolean(payload.data.deleted_course_ids?.length),
          emailQueued: payload.data.email_queued,
        },
      }));
    } catch (_error) {
      enqueue("error", "No se pudo completar la operación de usuario.");
    } finally {
      if (submitter) submitter.disabled = false;
    }
  }

  function initialize() {
    const panel = document.getElementById("admin-users-panel");

    if (!panel || panel.dataset?.usersBound === "true") return;
    if (panel.dataset) panel.dataset.usersBound = "true";

    panel.addEventListener("submit", async (event) => {
      const form = event.target.closest?.(FORM_SELECTOR);
      if (!form || !form.matches(FORM_SELECTOR)) return;

      event.preventDefault();
      await submitUserForm(form, event.submitter);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  window.AdminUsers = { initialize, submitUserForm };
})();
