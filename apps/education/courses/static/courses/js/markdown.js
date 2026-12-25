(function () {
  const icons = {
    bold: "M6 12h8a4 4 0 0 1 0 8H6V4h7a4 4 0 0 1 0 8",
    italic: "M19 4h-9m4 0-4 16m4 0H5",
    heading: "M5 5v14M19 5v14M5 12h14",
    list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
    code: "m8 6-6 6 6 6m8-12 6 6-6 6m-3-14-2 16",
    link: "M10 13a4 4 0 0 0 6 .5l4-4a4 4 0 0 0-5.7-5.7L12 6m0 12-2.3 2.2a4 4 0 0 1-5.7-5.7l4-4a4 4 0 0 1 6 .5",
    table: "M3 4h18v16H3zM3 9h18M3 14h18M10 9v11M15 9v11",
    preview: "M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12Zm13 0a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  };

  function buildEditor(el) {
    var mde = new EasyMDE({
      element: el,
      spellChecker: false,
      status: false,
      autoDownloadFontAwesome: false,
      toolbar: [
        {
          name: "bold",
          action: EasyMDE.toggleBold,
          className: "mde-bold",
          title: "Negrita",
        },
        {
          name: "italic",
          action: EasyMDE.toggleItalic,
          className: "mde-italic",
          title: "Cursiva",
        },
        {
          name: "heading",
          action: EasyMDE.toggleHeadingSmaller,
          className: "mde-heading",
          title: "Encabezado",
        },
        "|",
        {
          name: "unordered-list",
          action: EasyMDE.toggleUnorderedList,
          className: "mde-list",
          title: "Lista",
        },
        {
          name: "code",
          action: EasyMDE.toggleCodeBlock,
          className: "mde-code",
          title: "Código",
        },
        {
          name: "link",
          action: EasyMDE.drawLink,
          className: "mde-link",
          title: "Enlace",
        },
        {
          name: "table",
          action: EasyMDE.drawTable,
          className: "mde-table",
          title: "Tabla",
        },
        "|",
        {
          name: "preview",
          action: EasyMDE.togglePreview,
          className: "mde-preview",
          title: "Vista previa",
        },
      ],
      placeholder: el.getAttribute("placeholder") || "Escribe en Markdown…",
      minHeight: "160px",
    });
    const toolbar = mde.codemirror.getWrapperElement().previousElementSibling;
    for (const [name, path] of Object.entries(icons)) {
      const button = toolbar?.querySelector(`.mde-${name}`);
      if (!button) continue;
      button.setAttribute("aria-label", button.title);
      button.classList.add("mde-icon");
      button.insertAdjacentHTML("beforeend", `<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`);
    }

    var form = el.closest("form");
    if (!form) return mde;

    var container = el.parentNode.querySelector(".EasyMDEContainer") || el.parentNode;

    var errorEl = document.createElement("p");
    errorEl.className = "markdown-error";
    errorEl.textContent = el.dataset.requiredMessage || "Este campo es obligatorio.";
    errorEl.style.cssText =
      "color:#f87171;font-size:0.75rem;line-height:1.4;margin-top:0.5rem;display:none;";
    container.parentNode.insertBefore(errorEl, container.nextSibling);

    function setInvalid(invalid) {
      container.style.borderColor = invalid ? "#ef4444" : "";
      container.style.boxShadow = invalid ? "0 0 0 1px #ef4444" : "";
      errorEl.style.display = invalid ? "block" : "none";
    }

    function validate() {
      setInvalid(!!el.dataset.required && !mde.value().trim());
    }

    mde.codemirror.on("change", validate);

    form.addEventListener("submit", function (e) {
      mde.codemirror.save();
      if (el.dataset.required && !mde.value().trim()) {
        e.preventDefault();
        setInvalid(true);
        mde.codemirror.focus();
        window.scrollTo({
          top: container.getBoundingClientRect().top + window.scrollY - 80,
          behavior: "smooth",
        });
      }
    });

    return mde;
  }

  function initEditor(scope = document) {
    if (!window.EasyMDE) return;
    scope.querySelectorAll("textarea[data-markdown]").forEach(function (el) {
      if (el.dataset.mdeInit) {
        el._markdownEditor?.codemirror.refresh();
        return;
      }
      el.dataset.mdeInit = "1";

      // EasyMDE oculta el <textarea> original (display:none). Un campo
      // "required" oculto hace que el navegador bloquee el submit con
      // "An invalid form control ... is not focusable". Quitamos el atributo
      // nativo y validamos nosotros sobre el contenido del editor.
      el.dataset.required = el.hasAttribute("required") ? "1" : "";
      el.removeAttribute("required");

      el._markdownEditor = buildEditor(el);
    });
  }

  document.addEventListener("markdown:mount", (event) =>
    initEditor(event.detail?.root || document),
  );
  document.addEventListener("markdown:save", () =>
    document
      .querySelectorAll("textarea[data-markdown]")
      .forEach((el) => el._markdownEditor?.codemirror.save()),
  );

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => initEditor());
  } else {
    initEditor();
  }
})();
