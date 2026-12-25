(() => {
  const PANEL_ID = "admin-category-list";
  const CREATE_FORM_ID = "category-create-form";
  const ROW_SELECTOR = "[data-category-row]";
  const RENAME_FORM = "[data-category-rename-form]";
  const DELETE_FORM = "[data-category-delete-form]";
  const NAME_FIELD = "[data-category-name]";
  const EDIT_BUTTON = "[data-category-edit]";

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

  async function postForm(form, submitter) {
    const formData = new FormData(form);

    if (submitter?.name) formData.append(submitter.name, submitter.value || "");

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
      enqueue("error", "No se pudo completar la operación de categoría.");
      return null;
    }
  }

  function handleDelete(form) {
    const row = form.closest(ROW_SELECTOR);
    const name =
      row?.querySelector(NAME_FIELD)?.textContent.trim() ||
      form.dataset.categoryName ||
      "este elemento";
    const run = async () => {
      const button = form.querySelector("button");
      if (button.disabled) return;
      button.disabled = true;
      try {
        const payload = await postForm(form);
        if (payload?.success) document.dispatchEvent(new CustomEvent("categories:changed"));
      } finally {
        button.disabled = false;
      }
    };

    if (window.SweetAlertConfig?.confirmDelete) {
      window.SweetAlertConfig.confirmDelete(name, run);
    } else if (window.confirm(`¿Eliminar la categoría ${name}?`)) {
      run();
    }
  }

  function startEditing(nameField, editButton) {
    if (nameField.dataset.editing === "true" || editButton?.disabled) return;

    nameField.dataset.editing = "true";
    nameField.dataset.originalValue = nameField.textContent.trim();
    nameField.setAttribute("role", "textbox");
    nameField.contentEditable = "true";
    nameField.focus();

    const range = document.createRange();
    range.selectNodeContents(nameField);

    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);

    if (editButton) editButton.hidden = true;
  }

  function stopEditing(nameField) {
    nameField.dataset.editing = "false";
    nameField.contentEditable = "false";
    nameField.removeAttribute("role");

    const editButton = nameField.closest(RENAME_FORM)?.querySelector(EDIT_BUTTON);
    if (editButton) editButton.hidden = false;
  }

  async function saveRename(form, nameField) {
    if (nameField.dataset.editing !== "true") return;
    const current = nameField.textContent.trim();
    const original = nameField.dataset.originalValue ?? "";

    if (current === original) {
      stopEditing(nameField);
      return;
    }

    stopEditing(nameField);
    const hidden = form.querySelector('input[name="name"]');
    const editButton = form.querySelector(EDIT_BUTTON);
    if (hidden) hidden.value = current;
    editButton.disabled = true;
    const payload = await postForm(form);
    editButton.disabled = false;

    if (payload?.success) {
      document.dispatchEvent(new CustomEvent("categories:changed"));
    } else {
      nameField.textContent = original;
    }
  }

  function bindNameField(row) {
    const form = row.querySelector(RENAME_FORM);
    const nameField = row.querySelector(NAME_FIELD);
    const editButton = row.querySelector(EDIT_BUTTON);

    if (!form || !nameField) return;

    editButton?.addEventListener("click", () => startEditing(nameField, editButton));
    nameField.addEventListener("dblclick", () => startEditing(nameField, editButton));

    nameField.addEventListener("keydown", (event) => {
      // El código 229 cubre la confirmación del IME en versiones de Safari.
      if (event.isComposing || event.keyCode === 229) return;

      if (event.key === "Enter") {
        event.preventDefault();
        saveRename(form, nameField);
      } else if (event.key === "Escape") {
        nameField.textContent = nameField.dataset.originalValue ?? "";
        stopEditing(nameField);
        editButton?.focus();
      }
    });

    nameField.addEventListener("blur", () => {
      if (nameField.dataset.editing === "true") {
        saveRename(form, nameField);
      }
    });
  }

  function initializePanel() {
    const panel = document.getElementById(PANEL_ID);

    if (!panel || panel.dataset?.categoriesBound === "true") return;
    if (panel.dataset) panel.dataset.categoriesBound = "true";

    panel.addEventListener("submit", async (event) => {
      const form = event.target.closest(`${RENAME_FORM}, ${DELETE_FORM}`);

      if (!form) return;
      event.preventDefault();

      if (form.matches(DELETE_FORM)) {
        handleDelete(form);
        return;
      }

      if (form.matches(RENAME_FORM)) {
        await saveRename(form, form.querySelector(NAME_FIELD));
      }
    });

    panel.querySelectorAll(ROW_SELECTOR).forEach(bindNameField);
  }

  function initializeCreateForm() {
    const form = document.getElementById(CREATE_FORM_ID);
    if (!form || form.dataset?.bound === "true") return;

    form.dataset.bound = "true";
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector("button");
      if (button.disabled) return;
      button.disabled = true;
      try {
        const payload = await postForm(form, event.submitter);
        if (!payload?.success) return;
        form.reset();
        form.elements.name.focus();
        document.dispatchEvent(new CustomEvent("categories:changed"));
      } finally {
        button.disabled = false;
      }
    });
  }

  function initialize() {
    initializePanel();
    initializeCreateForm();
    document.getElementById("admin-categories-panel")?.addEventListener(
      "dashboard:results", initializePanel,
    );
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }

  window.AdminCategories = { initialize, initializePanel, initializeCreateForm };
})();
