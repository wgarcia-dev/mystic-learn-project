(() => {
  "use strict";

  const MAX_IMAGE_SIZE = 5 * 1024 * 1024;
  const dialog = document.querySelector("[data-image-dialog]");
  const dialogImage = dialog?.querySelector("[data-image-dialog-preview]");
  const dialogClose = dialog?.querySelector("[data-image-dialog-close]");
  let dialogTrigger = null;

  function closeDialog() {
    dialog?.close();
  }

  dialogClose?.addEventListener("click", closeDialog);
  dialog?.addEventListener("close", () => {
    dialogImage?.removeAttribute("src");
    dialogTrigger?.focus({ preventScroll: true });
  });

  function initialise(wrapper) {
    if (wrapper.dataset.imageUploadReady === "true") return;
    const input = wrapper.querySelector("[data-image-input]");
    const preview = wrapper.querySelector("[data-image-preview]");
    const error = wrapper.querySelector("[data-image-error]");
    const detail = wrapper.querySelector("[data-image-detail]");
    const reset = wrapper.querySelector("[data-image-reset]");
    const selection = wrapper.querySelector("[data-image-selection]");
    const previewLabel = wrapper.querySelector("[data-image-preview-label]");
    if (!input || !preview || !error || !detail || !reset) return;
    wrapper.dataset.imageUploadReady = "true";

    const initialMarkup = preview.innerHTML;
    const initialImageUrl = preview.querySelector("img")?.src || "";
    let objectUrl = null;

    function releaseObjectUrl() {
      if (!objectUrl) return;
      URL.revokeObjectURL(objectUrl);
      objectUrl = null;
    }

    function showError(message) {
      error.textContent = message;
      error.hidden = false;
      input.setAttribute("aria-invalid", "true");
    }

    function clearError() {
      error.textContent = "";
      error.hidden = true;
      input.removeAttribute("aria-invalid");
    }

    function restoreInitial() {
      releaseObjectUrl();
      input.value = "";
      preview.innerHTML = initialMarkup;
      preview.classList.toggle(
        "upload-dropzone__preview--empty",
        !preview.querySelector("img"),
      );
      detail.hidden = !preview.querySelector("img");
      reset.hidden = true;
      if (selection) selection.textContent = "";
      if (previewLabel) previewLabel.textContent = "Imagen guardada";
      clearError();
      wrapper.dispatchEvent(
        new CustomEvent("image-upload:reset", {
          bubbles: true,
          detail: { url: initialImageUrl },
        }),
      );
    }

    function render(file) {
      if (!file || !file.type.startsWith("image/")) {
        restoreInitial();
        showError("Selecciona un archivo de imagen válido.");
        return;
      }
      if (file.size > MAX_IMAGE_SIZE) {
        restoreInitial();
        showError("La imagen supera el límite de 5 MB.");
        return;
      }

      releaseObjectUrl();
      objectUrl = URL.createObjectURL(file);
      const image = document.createElement("img");
      image.src = objectUrl;
      image.alt = `Vista previa de ${file.name}`;
      preview.replaceChildren(image);
      preview.classList.remove("upload-dropzone__preview--empty");
      detail.hidden = false;
      reset.hidden = false;
      if (selection) selection.textContent = file.name;
      if (previewLabel) previewLabel.textContent = "Nueva imagen · pendiente de guardar";
      clearError();
      wrapper.dispatchEvent(
        new CustomEvent("image-upload:preview", {
          bubbles: true,
          detail: { url: objectUrl },
        }),
      );
    }

    input.addEventListener("change", () => {
      if (input.files.length) render(input.files[0]);
      else restoreInitial();
    });
    wrapper.addEventListener("dragenter", (event) => {
      event.preventDefault();
      wrapper.classList.add("drag-over");
    });
    wrapper.addEventListener("dragover", (event) => event.preventDefault());
    wrapper.addEventListener("dragleave", (event) => {
      if (!wrapper.contains(event.relatedTarget)) wrapper.classList.remove("drag-over");
    });
    wrapper.addEventListener("drop", (event) => {
      event.preventDefault();
      wrapper.classList.remove("drag-over");
      const [file] = event.dataTransfer.files;
      if (!file) return;
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      render(file);
    });
    reset.addEventListener("click", restoreInitial);
    detail.addEventListener("click", () => {
      const image = preview.querySelector("img");
      if (!dialog || !dialogImage || !image) return;
      dialogTrigger = detail;
      dialogImage.src = image.src;
      dialogImage.alt = image.alt;
      dialog.showModal();
    });
    window.addEventListener("pagehide", releaseObjectUrl, { once: true });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-image-upload]").forEach(initialise);
    new MutationObserver((records) => {
      records.forEach((record) => {
        record.addedNodes.forEach((node) => {
          if (!(node instanceof Element)) return;
          if (node.matches("[data-image-upload]")) initialise(node);
          node.querySelectorAll?.("[data-image-upload]").forEach(initialise);
        });
      });
    }).observe(document.body, { childList: true, subtree: true });
  });
})();
