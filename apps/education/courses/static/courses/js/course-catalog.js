(function () {
  "use strict";

  const catalogForm = document.querySelector("#catalog-filter-form");
  const results = document.querySelector("#catalog-results");
  const errorMessage = document.querySelector("#catalog-error");
  const status = document.querySelector("#catalog-status");
  if (!catalogForm || !results || !errorMessage || !status) return;

  const filterInputs = [...catalogForm.querySelectorAll("input[name], select[name]")];
  const filterDetails = catalogForm.querySelector("[data-catalog-filter-details]");
  const filterSelects = [...catalogForm.querySelectorAll("select[name]")];
  const toggle = catalogForm.querySelector("#filter-toggle");
  const options = catalogForm.querySelector("#filter-options");
  function expandFilters(expanded) {
    options.hidden = !expanded;
    toggle.setAttribute("aria-expanded", String(expanded));
  }
  if (toggle && options) {
    toggle.hidden = false;
    expandFilters(filterSelects.some(select => select.value));
    toggle.addEventListener("click", () => expandFilters(options.hidden));
  }
  let activeAbortController;
  let debounceTimeout;

  function currentFilterUrl() {
    const url = new URL(catalogForm.action, window.location.origin);
    url.search = "";
    filterInputs.forEach((input) => {
      if (input.value) url.searchParams.set(input.name, input.value);
    });
    url.searchParams.set("page", "1");
    return url;
  }

  function replaceCategoryOptions(categories) {
    const categorySelect = document.querySelector("#filter-category");
    if (!categorySelect || !Array.isArray(categories)) return;
    const selected = categorySelect.value;
    const currentOptions = [...categorySelect.options].slice(1);
    if (currentOptions.length === categories.length && currentOptions.every(
      (option, index) => option.value === categories[index].slug && option.text === categories[index].name,
    )) return;
    categorySelect.replaceChildren(
      new Option("Todas", ""),
      ...categories.map(({ slug, name }) => new Option(name, slug)),
    );
    categorySelect.value = categories.some(({ slug }) => slug === selected) ? selected : "";
  }

  async function requestCatalog(url, historyAction) {
    clearTimeout(debounceTimeout);
    activeAbortController?.abort();
    const controller = new AbortController();
    activeAbortController = controller;
    results.setAttribute("aria-busy", "true");
    errorMessage.hidden = true;
    status.textContent = "Actualizando resultados…";

    try {
      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          "X-Requested-With": "XMLHttpRequest",
          Accept: "application/json",
        },
      });
      if (!response.ok) throw new Error();
      const payload = await response.json();
      if (!payload.success || typeof payload.data?.html !== "string") throw new Error();
      if (controller.signal.aborted) return;

      const restoreResultsFocus = results.contains(document.activeElement);
      results.innerHTML = payload.data.html;
      replaceCategoryOptions(payload.data.filters?.categories);
      const params = new URL(url, window.location.origin).searchParams;
      filterDetails?.toggleAttribute(
        "data-has-filters",
        filterSelects.some((select) => Boolean(params.get(select.name))),
      );
      if (historyAction === "push") history.pushState({}, "", url);
      if (historyAction === "replace") history.replaceState({}, "", url);

      const heading = results.querySelector("#catalog-results-title");
      if (restoreResultsFocus && heading) {
        status.textContent = "";
        heading.focus();
      } else {
        const count = heading?.querySelector("[data-catalog-count]");
        status.textContent = count ? `Resultados: ${count.textContent.trim()}` : "";
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        status.textContent = "";
        errorMessage.textContent = "Mostramos los resultados anteriores. Vuelve a aplicar los filtros para intentarlo de nuevo.";
        errorMessage.hidden = false;
      }
    } finally {
      if (activeAbortController === controller) {
        activeAbortController = null;
        results.setAttribute("aria-busy", "false");
      }
    }
  }

  function applyFilters() {
    requestCatalog(currentFilterUrl(), "replace");
  }

  catalogForm.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilters();
  });
  function scheduleSearch(event) {
    if (event.target.type !== "search") return;
    activeAbortController?.abort();
    clearTimeout(debounceTimeout);
    if (!event.isComposing) debounceTimeout = setTimeout(applyFilters, 250);
  }
  catalogForm.addEventListener("input", scheduleSearch);
  catalogForm.addEventListener("compositionend", scheduleSearch);
  catalogForm.addEventListener("change", (event) => {
    if (event.target.matches("select")) applyFilters();
  });

  results.addEventListener("click", (event) => {
    const link = event.target.closest("nav[aria-label='Paginación'] a[href]");
    if (!link || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const url = new URL(link.href);
    if (!url.searchParams.has("page")) return;
    event.preventDefault();
    requestCatalog(url, "push");
  });

  window.addEventListener("popstate", () => {
    const url = new URL(window.location.href);
    filterInputs.forEach((input) => {
      input.value = url.searchParams.get(input.name) || "";
    });
    requestCatalog(url);
  });

  document.addEventListener("categories:changed", () => requestCatalog(currentFilterUrl()));
})();
