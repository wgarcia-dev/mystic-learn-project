document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-quiz-player]");
  if (!form) return;
  event.preventDefault();
  const button = event.submitter || form.querySelector('button[type="submit"]');
  if (button.disabled) return;
  button.disabled = true;
  const block = form.closest("[data-block-id]");
  const y = block.getBoundingClientRect().top;
  try {
    const response = await fetch(form.action || window.location.href, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    if (!response.ok)
      throw new Error("No se pudo evaluar el cuestionario. Inténtalo nuevamente.");
    const result = await response.json();
    const template = document.createElement("template");
    template.innerHTML = result.html;
    const replacement = template.content.firstElementChild;
    block.replaceWith(replacement);
    document
      .querySelectorAll("[data-progress-fill]")
      .forEach((el) => {
        el.value = result.percentage;
      });
    document
      .querySelectorAll("[data-progress-value]")
      .forEach((el) => (el.textContent = Math.round(result.percentage)));
    document.querySelector("[data-lesson-navigation]").innerHTML = result.navigation;
    window.scrollBy(0, replacement.getBoundingClientRect().top - y);
    replacement.querySelector("[data-quiz-result]")?.focus({ preventScroll: true });
  } catch (error) {
    window.AlertQueue?.enqueue({ type: "error", message: error.message });
  } finally {
    button.disabled = false;
  }
});
