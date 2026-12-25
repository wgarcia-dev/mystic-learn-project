document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-course-status-form]");
  if (!form) return;
  event.preventDefault();
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = true;
  try {
    const data = new FormData(form);
    if (data.get("active") === "false") {
      if (!window.Swal)
        throw new Error("No se pudo cargar el diálogo. Recarga la página.");
      const result = await window.Swal.fire({
        title: "Pausar curso",
        text: "Explica el motivo que recibirán los estudiantes por correo. Sus inscripciones y progreso se conservarán.",
        input: "textarea",
        inputLabel: "Motivo de la pausa",
        inputAttributes: { maxlength: 1000 },
        showCancelButton: true,
        confirmButtonText: "Pausar y notificar",
        cancelButtonText: "Cancelar",
        allowOutsideClick: false,
        allowEscapeKey: false,
        inputValidator: (value) =>
          value.trim().length < 10 ? "Escribe al menos 10 caracteres." : undefined,
      });
      if (!result.isConfirmed) return;
      data.set("reason", result.value.trim());
    }
    const response = await fetch(form.action, { method: "POST", body: data });
    const payload = await response.json();
    if (!response.ok || !payload.success)
      throw new Error(payload.message || "No se pudo cambiar el estado.");
    form.elements.active.value = payload.active ? "false" : "true";
    button.textContent = payload.active ? "Pausar curso" : "Reactivar curso";
    form
      .closest("[data-course-status]")
      ?.querySelectorAll("[data-course-status-label]")
      .forEach((label) => {
        label.textContent = payload.active ? "Curso activo" : "Curso en mantenimiento";
      });
    document.dispatchEvent(new CustomEvent("courses:changed"));
    window.AlertQueue?.enqueue({ type: "success", message: payload.message });
  } catch (error) {
    window.AlertQueue?.enqueue({ type: "error", message: error.message });
  } finally {
    button.disabled = false;
  }
});
