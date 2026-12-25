(function () {
  "use strict";

  function showMessage(type, message) {
    window.AlertQueue?.enqueue({ type, message });
  }

  function updateRating(data) {
    const rating = document.getElementById("course-rating-value");
    const count = document.getElementById("course-rating-count");
    if (rating) rating.textContent = `${data.rating.toFixed(1)} / 5`;
    if (count)
      count.textContent = `${data.rating_count} reseña${data.rating_count === 1 ? "" : "s"}`;
  }

  function renderResult(data) {
    if (data.kind === "reply") {
      const children = document.querySelector(
        `[data-children-for="${data.parent_id}"]`,
      );
      if (children) children.insertAdjacentHTML("beforeend", data.html);
      return;
    }

    const list = document.getElementById("reviews-list");
    const current = document.querySelector(`[data-comment-id="${data.review_id}"]`);
    document.getElementById("reviews-empty")?.remove();
    if (current) current.outerHTML = data.html;
    else if (list) list.insertAdjacentHTML("afterbegin", data.html);
    updateRating(data);
  }

  async function submitComment(form) {
    const submit = form.querySelector('[type="submit"]');
    const focusTarget = form.querySelector("textarea, input[name='comment']");
    const scrollTop = window.scrollY;
    if (submit) submit.disabled = true;

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        headers: {
          "X-Requested-With": "XMLHttpRequest",
          "X-CSRFToken": form.querySelector('[name="csrfmiddlewaretoken"]').value,
        },
      });
      const payload = await response.json();
      if (!response.ok || !payload.success) {
        throw new Error(payload.message || "No se pudo publicar el comentario.");
      }
      renderResult(payload.data);
      form.reset();
      form.querySelectorAll("textarea, input[name='comment']").forEach((field) => {
        field.value = "";
        field.defaultValue = "";
        field.dispatchEvent(new Event("input", { bubbles: true }));
      });
      form.querySelectorAll("input[name='rating']").forEach((field) => {
        field.checked = false;
        field.defaultChecked = false;
      });
      window.scrollTo({ top: scrollTop });
      const reply = form.closest("details.comment-reply");
      if (reply) {
        reply.open = false;
        reply.querySelector("summary")?.focus({ preventScroll: true });
      } else {
        focusTarget?.focus({ preventScroll: true });
      }
      showMessage("success", payload.message);
    } catch (error) {
      showMessage("error", error.message || "Ocurrió un error inesperado.");
    } finally {
      if (submit) submit.disabled = false;
    }
  }

  async function deleteComment(form) {
    const comment = form.closest("[data-comment-id]");
    const parent = comment?.parentElement.closest("[data-comment-id]");
    const nextComment = comment?.nextElementSibling?.querySelector(
      "button, input, textarea, a[href]",
    );
    const previousComment = comment?.previousElementSibling?.querySelector(
      "button, input, textarea, a[href]",
    );
    const fallback = document.getElementById("reviews-list");
    const focusAfterDelete =
      nextComment ||
      previousComment ||
      parent?.querySelector(".comment-reply summary") ||
      fallback;
    const scrollTop = window.scrollY;
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      credentials: "same-origin",
      headers: {
        "X-Requested-With": "XMLHttpRequest",
        "X-CSRFToken": form.querySelector('[name="csrfmiddlewaretoken"]').value,
      },
    });
    const payload = await response.json();
    if (!response.ok || !payload.success) {
      throw new Error(payload.message || "No se pudo eliminar el comentario.");
    }
    comment?.remove();
    window.scrollTo({ top: scrollTop });
    focusAfterDelete?.focus({ preventScroll: true });
    showMessage("success", payload.message);
  }

  document.addEventListener("submit", function (event) {
    const commentForm = event.target.closest("form[data-comment-form]");
    if (commentForm) {
      event.preventDefault();
      submitComment(commentForm);
      return;
    }
    const deleteForm = event.target.closest("form[data-comment-delete]");
    if (!deleteForm) return;
    event.preventDefault();
    deleteComment(deleteForm).catch((error) => showMessage("error", error.message));
  });
})();
