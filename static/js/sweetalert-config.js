/** SweetAlert se reserva para confirmar acciones destructivas explícitas. */
const SweetAlertConfig = {
  async confirmUserDelete(username) {
    const result = await Swal.fire({
      title: "Eliminar cuenta",
      customClass: { popup: "swal2-destructive" },
      text: `Se informará a ${username} del motivo de la eliminación.`,
      input: "textarea",
      inputLabel: "Motivo",
      inputPlaceholder: "Explica el motivo de forma clara y respetuosa…",
      inputAttributes: { maxlength: "1000" },
      showCancelButton: true,
      allowOutsideClick: false,
      reverseButtons: true,
      confirmButtonText: "Eliminar e informar",
      cancelButtonText: "Cancelar",
      inputValidator: (value) =>
        value.trim().length < 10
          ? "Escribe un motivo de al menos 10 caracteres."
          : undefined,
    });
    return result.isConfirmed ? result.value.trim() : null;
  },
  confirmAction(message) {
    return Swal.fire({
      title: "Eliminar",
      text: message,
      icon: "warning",
      customClass: { popup: "swal2-destructive" },
      showCancelButton: true,
      confirmButtonText: "Eliminar",
      cancelButtonText: "Cancelar",
      reverseButtons: true,
      focusCancel: true,
    }).then((result) => result.isConfirmed);
  },
  async confirmDelete(itemName, onConfirm) {
    const confirmed = await SweetAlertConfig.confirmAction(
      `¿Estás seguro de que deseas eliminar ${itemName}? Esta acción no se puede deshacer.`,
    );
    if (confirmed && typeof onConfirm === "function") onConfirm();
    return confirmed;
  },
};

window.SweetAlertConfig = SweetAlertConfig;

function setupFormConfirmations() {
  document.querySelectorAll("form [data-confirm-delete]").forEach((button) => {
    if (button.dataset.confirmBound === "true") return;
    button.dataset.confirmBound = "true";
    button.addEventListener("click", function (event) {
      if (!this.form) return;
      event.preventDefault();
      SweetAlertConfig.confirmDelete(
        this.dataset.confirmDelete || "este elemento",
        () => {
          if (typeof this.form.requestSubmit === "function") {
            this.form.requestSubmit(this);
            return;
          }
          if (this.form.dataset.ajaxSubmit) {
            const submitEvent = new Event("submit", {
              bubbles: true,
              cancelable: true,
            });
            Object.defineProperty(submitEvent, "submitter", { value: this });
            this.form.dispatchEvent(submitEvent);
            return;
          }
          this.form.submit();
        },
      );
    });
  });
}

if (document.readyState === "loading")
  document.addEventListener("DOMContentLoaded", setupFormConfirmations, { once: true });
else setupFormConfirmations();
