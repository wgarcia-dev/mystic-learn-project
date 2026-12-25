(function () {
  "use strict";

  const LESSON_UPDATE_KEY = "mystic-learn:lesson-metadata-update";

  function applyPendingLessonUpdate() {
    let update;

    try {
      update = JSON.parse(window.sessionStorage?.getItem(LESSON_UPDATE_KEY) || "null");
    } catch (_error) {
      window.sessionStorage?.removeItem(LESSON_UPDATE_KEY);
      return;
    }

    if (!update?.lessonId || typeof update.title !== "string") return;
    const lesson = document.querySelector(
      `[data-content-id="${update.lessonId}"] [data-lesson-title]`,
    );

    if (lesson) {
      lesson.textContent = update.title;
      window.sessionStorage?.removeItem(LESSON_UPDATE_KEY);
    }
  }

  function rememberLessonUpdate(update) {
    try {
      window.sessionStorage?.setItem(LESSON_UPDATE_KEY, JSON.stringify(update));
    } catch (_error) {
      // El encabezado se actualiza aunque el almacenamiento no esté disponible.
    }
  }

  function csrfToken() {
    return (
      document.cookie
        .split("; ")
        .find((row) => row.startsWith("csrftoken="))
        ?.split("=")[1] || ""
    );
  }

  async function reorder(url, order, extraPayload = {}) {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      body: JSON.stringify({ order, ...extraPayload }),
    });
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.message || "No se pudo guardar el orden.");
    }
    window.AlertQueue?.enqueue({ type: "success", message: payload.message });
    return payload;
  }

  function moveItem(item, direction, itemSelector) {
    const sibling =
      direction === "up" ? item.previousElementSibling : item.nextElementSibling;
    if (!sibling?.matches(itemSelector)) return false;
    if (direction === "up") {
      item.parentElement.insertBefore(item, sibling);
    } else {
      item.parentElement.insertBefore(sibling, item);
    }
    return true;
  }

  function captureDomOrder(container, itemSelector) {
    return Array.from(container.querySelectorAll(itemSelector));
  }

  function updateBoundaryButtons(container, itemSelector, attribute) {
    const items = Array.from(container.querySelectorAll(itemSelector));
    items.forEach(function (item, index) {
      const up = item.querySelector(`[${attribute}="up"]`);
      const down = item.querySelector(`[${attribute}="down"]`);
      if (up) up.disabled = index === 0;
      if (down) down.disabled = index === items.length - 1;
    });
  }

  function restoreDomOrder(container, snapshot) {
    snapshot.forEach((item) => container.appendChild(item));
  }

  function announce(container, message) {
    const status =
      container
        .closest("[data-lesson-builder]")
        ?.querySelector("[data-reorder-status]") ||
      document.querySelector("#modules-list [data-reorder-status]");
    if (status) status.textContent = message;
  }

  function initializeCourseManage() {
    applyPendingLessonUpdate();
    const manageRoot = document.querySelector("#modules-list[data-module-reorder-url]");
    if (!manageRoot) return;
    const modules = manageRoot.querySelector("[data-module-sortable]");
    if (!modules) return;

    if (modules.dataset.sortableReady === "true") return;
    if (!window.Sortable) {
      window.addEventListener(
        "load",
        function () {
          if (window.Sortable) {
            initializeCourseManage();
          } else {
            announce(manageRoot, "No se pudo activar el ordenamiento por arrastre.");
            window.AlertQueue?.enqueue({
              type: "error",
              message: "No se pudo cargar el ordenamiento por arrastre.",
            });
          }
        },
        { once: true },
      );
      return;
    }

    modules.dataset.sortableReady = "true";

    window.Sortable.create(modules, {
      animation: 170,
      draggable: "[data-module-id]",
      handle: ".module-drag-handle",
      ghostClass: "sortable-ghost",
      chosenClass: "sortable-chosen",
      dragClass: "sortable-drag",
      forceFallback: true,
      fallbackOnBody: true,
      fallbackTolerance: 4,
      scroll: true,
      onStart: function () {
        modules._reorderSnapshot = captureDomOrder(modules, "[data-module-id]");
        document.body.classList.add("is-sorting");
      },
      onEnd: async function (event) {
        document.body.classList.remove("is-sorting");
        if (event.oldDraggableIndex === event.newDraggableIndex) {
          delete modules._reorderSnapshot;
          return;
        }
        const order = Array.from(
          modules.querySelectorAll("[data-module-id]"),
          (item) => item.dataset.moduleId,
        );
        try {
          const payload = await reorder(manageRoot.dataset.moduleReorderUrl, order, {
            offset: Number(manageRoot.dataset.moduleOffset || 0),
          });
          announce(modules, payload.message || "Orden de módulos actualizado.");
        } catch (error) {
          restoreDomOrder(modules, modules._reorderSnapshot || []);
          announce(modules, error.message);
          window.AlertQueue?.enqueue({ type: "error", message: error.message });
        } finally {
          delete modules._reorderSnapshot;
        }
      },
    });

    modules.querySelectorAll("[data-contents-module]").forEach(function (list) {
      window.Sortable.create(list, {
        animation: 140,
        draggable: "[data-content-id]",
        handle: ".lesson-drag-handle",
        ghostClass: "sortable-ghost",
        chosenClass: "sortable-chosen",
        dragClass: "sortable-drag",
        forceFallback: true,
        fallbackOnBody: true,
        fallbackTolerance: 4,
        scroll: true,
        onStart: function () {
          list._reorderSnapshot = captureDomOrder(list, "[data-content-id]");
          document.body.classList.add("is-sorting");
        },
        onEnd: async function (event) {
          document.body.classList.remove("is-sorting");
          if (event.oldDraggableIndex === event.newDraggableIndex) {
            delete list._reorderSnapshot;
            return;
          }
          const order = Array.from(
            list.querySelectorAll("[data-content-id]"),
            (item) => item.dataset.contentId,
          );
          try {
            const payload = await reorder(list.dataset.reorderUrl, order);
            announce(list, payload.message || "Orden de lecciones actualizado.");
          } catch (error) {
            restoreDomOrder(list, list._reorderSnapshot || []);
            announce(list, error.message);
            window.AlertQueue?.enqueue({
              type: "error",
              message: error.message,
            });
          } finally {
            delete list._reorderSnapshot;
          }
        },
      });
    });
  }

  if (typeof window.addEventListener === "function") {
    window.addEventListener("pageshow", applyPendingLessonUpdate);
  }
  initializeCourseManage();

  const root = document.querySelector("[data-lesson-builder]");
  if (!root) return;
  const list = root.querySelector("[data-block-list]");
  const csrf = root.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

  async function request(url, options) {
    const response = await fetch(url, options);
    const payload = await response.json();
    if (!response.ok || !payload.success)
      throw new Error(payload.message || "No se pudo guardar el cambio.");
    return payload;
  }

  const blockDialog = root.querySelector("[data-block-dialog]");
  const blockDialogContent = root.querySelector("[data-block-dialog-content]");

  function mountBlockForm(html) {
    blockDialogContent.innerHTML = html;
    document.dispatchEvent(
      new CustomEvent("markdown:mount", {
        detail: { root: blockDialogContent },
      }),
    );
    document.dispatchEvent(
      new CustomEvent("quiz-builder:mount", {
        detail: { root: blockDialogContent },
      }),
    );
  }

  async function openBlockForm(url, editingBlockId = "") {
    const response = await fetch(url, {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    if (!response.ok) throw new Error("No se pudo abrir el formulario del bloque.");
    mountBlockForm(await response.text());
    blockDialog.dataset.editingBlockId = editingBlockId;
    blockDialog.showModal();
    blockDialog.scrollTop = 0;
    blockDialogContent
      .querySelectorAll("textarea[data-markdown]")
      .forEach((el) => el._markdownEditor?.codemirror.refresh());
    document.dispatchEvent(
      new CustomEvent("markdown:mount", {
        detail: { root: blockDialogContent },
      }),
    );
    blockDialog.querySelector("input:not([type=hidden]), textarea, select")?.focus({ preventScroll: true });
  }

  async function confirmDestructive(message) {
    if (window.SweetAlertConfig?.confirmAction) return window.SweetAlertConfig.confirmAction(message);
    return window.confirm(message);
  }

  root.addEventListener("submit", async function (event) {
    const metadata = event.target.closest("[data-lesson-metadata]");
    if (metadata) {
      event.preventDefault();
      try {
        const payload = await request(metadata.action, {
          method: "POST",
          headers: { "X-CSRFToken": csrf },
          body: new FormData(metadata),
        });
        root.querySelector("[data-lesson-title]").textContent = payload.title;
        rememberLessonUpdate({
          lessonId: payload.lesson_id,
          title: payload.title,
        });
        window.AlertQueue?.enqueue({
          type: "success",
          message: "Datos de la lección guardados.",
        });
      } catch (error) {
        window.AlertQueue?.enqueue({ type: "error", message: error.message });
      }
      return;
    }
    const form = event.target.closest("[data-block-form]");
    if (!form || event.defaultPrevented) return;
    event.preventDefault();
    document.dispatchEvent(new CustomEvent("markdown:save"));
    const submit = form.querySelector('[type="submit"]');
    if (submit?.disabled) return;
    if (submit) submit.disabled = true;
    submit?.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "X-CSRFToken": csrf, "X-Requested-With": "XMLHttpRequest" },
        body: new FormData(form),
      });
      const payload = await response.json();
      if (!response.ok || !payload.success) {
        if (payload.form_html) mountBlockForm(payload.form_html);
        throw new Error(payload.message || "Revisa los campos del bloque.");
      }
      const fragment = document.createRange().createContextualFragment(payload.html);
      const replacement = fragment.firstElementChild;
      const editingId = blockDialog.dataset.editingBlockId;
      if (editingId) {
        list.querySelector(`[data-block-id="${editingId}"]`)?.replaceWith(replacement);
      } else {
        list.querySelector("[data-empty-state]")?.remove();
        list.appendChild(replacement);
      }
      blockDialog.close();
      blockDialogContent.replaceChildren();
      document.dispatchEvent(new CustomEvent("video:mount"));
      updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
      window.AlertQueue?.enqueue({
        type: "success",
        message: "Bloque guardado.",
      });
    } catch (error) {
      window.AlertQueue?.enqueue({ type: "error", message: error.message });
    } finally {
      if (submit) submit.disabled = false;
      submit?.removeAttribute("aria-busy");
    }
  });

  root.addEventListener("click", async (event) => {
    const move = event.target.closest("[data-move-block]");
    const create = event.target.closest("[data-create-url]");
    const remove = event.target.closest("[data-delete-url]");
    const edit = event.target.closest("[data-edit-url]");
    const publication = event.target.closest("[data-publication-toggle]");
    try {
      if (move) {
        const block = move.closest("[data-block-id]");
        const direction = move.dataset.moveBlock;
        if (!block || list.dataset.reorderBusy === "true") return;
        if (!moveItem(block, direction, "[data-block-id]")) return;
        updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
        list.dataset.reorderBusy = "true";
        move.setAttribute("aria-busy", "true");
        try {
          const order = Array.from(
            list.querySelectorAll("[data-block-id]"),
            (element) => Number(element.dataset.blockId),
          );
          const payload = await request(root.dataset.reorderUrl, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrf,
            },
            body: JSON.stringify({ order }),
          });
          const message = payload.message || "Orden de bloques actualizado.";
          announce(list, message);
          window.AlertQueue?.enqueue({ type: "success", message });
        } catch (error) {
          moveItem(block, direction === "up" ? "down" : "up", "[data-block-id]");
          updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
          announce(list, error.message);
          window.AlertQueue?.enqueue({ type: "error", message: error.message });
        } finally {
          delete list.dataset.reorderBusy;
          move.removeAttribute("aria-busy");
        }
      } else if (publication) {
        const body = new FormData();
        body.set("is_published", publication.dataset.publicationToggle);
        publication.disabled = true;
        let payload;
        try {
          payload = await request(root.dataset.publicationUrl, {
            method: "POST",
            headers: { "X-CSRFToken": csrf },
            body,
          });
        } finally {
          publication.disabled = false;
        }
        publication.dataset.publicationToggle = payload.is_published ? "false" : "true";
        publication.textContent = payload.is_published
          ? "Volver a borrador"
          : "Publicar lección";
        root.querySelector("[data-publication-status]").textContent =
          payload.is_published
            ? "Visible para tus estudiantes"
            : "Borrador solo visible para el equipo";
        window.AlertQueue?.enqueue({
          type: "success",
          message: payload.message,
        });
      } else if (create) {
        await openBlockForm(create.dataset.createUrl);
      } else if (remove) {
        if (
          !(await confirmDestructive(
            remove.dataset.confirmMessage || "Eliminar este bloque?",
          ))
        )
          return;
        const payload = await request(remove.dataset.deleteUrl, {
          method: "POST",
          headers: { "X-CSRFToken": csrf },
        });
        remove.closest("[data-block-id]").remove();
        if (payload.is_empty) {
          const emptyState = document.createElement("div");
          emptyState.dataset.emptyState = "";
          emptyState.className =
            "rounded-xl border border-dashed border-void-500/50 bg-void-900/40 p-10 text-center text-void-400";
          emptyState.innerHTML =
            '<p class="font-tiny5 uppercase tracking-widest text-void-300">Lección vacía</p><p class="mt-2 text-sm text-void-500">Elige arriba el primer bloque de tu cuaderno.</p>';
          list.appendChild(emptyState);
        }
        const publicationStatus = root.querySelector("[data-publication-status]");
        const publicationToggle = root.querySelector("[data-publication-toggle]");
        if (publicationStatus) {
          publicationStatus.textContent = payload.is_published
            ? "Publicada"
            : "Borrador";
          publicationStatus.classList?.toggle("text-neon-400", payload.is_published);
          publicationStatus.classList?.toggle("text-cyber-300", !payload.is_published);
        }
        if (publicationToggle) {
          publicationToggle.dataset.publicationToggle = payload.is_published
            ? "false"
            : "true";
          publicationToggle.textContent = payload.is_published
            ? "Volver a borrador"
            : "Publicar lección";
        }
        if (payload.publication_message) announce(list, payload.publication_message);
        updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
      } else if (edit) {
        await openBlockForm(
          edit.dataset.editUrl,
          edit.closest("[data-block-id]").dataset.blockId,
        );
      }
    } catch (error) {
      window.AlertQueue?.enqueue({ type: "error", message: error.message });
    }
  });

  blockDialog.addEventListener("cancel", (event) => event.preventDefault());
  blockDialog.addEventListener("click", function (event) {
    if (event.target.closest("[data-block-form-cancel]")) {
      blockDialog.close();
      blockDialogContent.replaceChildren();
    }
  });

  root.addEventListener("keydown", async (event) => {
    const handle = event.target.closest("[data-drag-handle]");
    if (!handle || !event.altKey || !["ArrowUp", "ArrowDown"].includes(event.key))
      return;
    event.preventDefault();
    const block = handle.closest("[data-block-id]");
    const snapshot = captureDomOrder(list, "[data-block-id]");
    if (!moveItem(block, event.key === "ArrowUp" ? "up" : "down", "[data-block-id]"))
      return;
    try {
      await reorder(
        root.dataset.reorderUrl,
        captureDomOrder(list, "[data-block-id]").map((el) =>
          Number(el.dataset.blockId),
        ),
      );
    } catch (error) {
      restoreDomOrder(list, snapshot);
      announce(list, error.message);
    }
    handle.focus();
  });

  function initializeBlockSortable() {
    if (list.dataset.sortableReady === "true") return;
    if (!window.Sortable) {
      window.addEventListener(
        "load",
        function () {
          if (window.Sortable) {
            initializeBlockSortable();
          } else {
            announce(list, "No se pudo activar el ordenamiento por arrastre.");
            window.AlertQueue?.enqueue({
              type: "error",
              message: "No se pudo cargar el ordenamiento por arrastre.",
            });
          }
        },
        { once: true },
      );
      return;
    }

    list.dataset.sortableReady = "true";
    window.Sortable.create(list, {
      draggable: "[data-block-id]",
      handle: "[data-drag-handle]",
      animation: 160,
      ghostClass: "sortable-ghost",
      chosenClass: "sortable-chosen",
      dragClass: "sortable-drag",
      forceFallback: true,
      fallbackOnBody: true,
      fallbackTolerance: 4,
      scroll: true,
      onStart: () => {
        list._reorderSnapshot = captureDomOrder(list, "[data-block-id]");
        document.body.classList.add("is-sorting");
      },
      onEnd: async (event) => {
        document.body.classList.remove("is-sorting");
        if (event.oldDraggableIndex === event.newDraggableIndex) {
          delete list._reorderSnapshot;
          return;
        }
        const order = Array.from(list.querySelectorAll("[data-block-id]"), (el) =>
          Number(el.dataset.blockId),
        );
        try {
          const payload = await request(root.dataset.reorderUrl, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrf,
            },
            body: JSON.stringify({ order }),
          });
          updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
          const message = payload.message || "Orden de bloques actualizado.";
          announce(list, message);
          window.AlertQueue?.enqueue({ type: "success", message });
        } catch (error) {
          restoreDomOrder(list, list._reorderSnapshot || []);
          updateBoundaryButtons(list, "[data-block-id]", "data-move-block");
          announce(list, error.message);
          window.AlertQueue?.enqueue({ type: "error", message: error.message });
        } finally {
          delete list._reorderSnapshot;
        }
      },
    });
  }

  initializeBlockSortable();

  const initialBlockType = root.dataset.initialBlockType;
  if (initialBlockType) {
    const initialButton = root.querySelector(`[data-block-type="${initialBlockType}"]`);
    if (initialButton) {
      window.requestAnimationFrame(() => initialButton.click());
    }
  }
})();
