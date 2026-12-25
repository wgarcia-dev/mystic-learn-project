(() => {
  const panel = document.querySelector("[data-payment-status-url]");
  if (!panel) return;

  let attempts = 0;

  async function refresh() {
    try {
      const response = await fetch(panel.dataset.paymentStatusUrl, {
        cache: "no-store",
      });
      if (response.ok && (await response.json()).status === "completed") {
        window.location.reload();
        return;
      }
    } catch (_) {}

    if (++attempts < 12) {
      window.setTimeout(refresh, 5000);
    } else {
      panel.textContent =
        "La confirmación está tardando. Puedes volver a consultar este pago; no necesitas pagar de nuevo.";
    }
  }

  window.setTimeout(refresh, 3000);
})();
