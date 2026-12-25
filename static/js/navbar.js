(function () {
  "use strict";

  function initializeNavbar() {
    const header = document.querySelector(".site-nav");
    if (!header) return;

    const profileButton = header.querySelector("#profile-menu-btn");
    const profileMenu = header.querySelector("#profile-menu");
    const profileDropdown = header.querySelector("#profile-dropdown");
    const notificationButton = header.querySelector("#notif-menu-btn");
    const notificationMenu = header.querySelector("#notif-menu");
    const notificationDropdown = header.querySelector("#notif-dropdown");
    const navToggle = header.querySelector("#nav-toggle");
    const mobileMenu = header.querySelector("#mobile-menu");
    const openIcon = header.querySelector("#nav-icon-open");
    const closeIcon = header.querySelector("#nav-icon-close");

    function setExpanded(button, dropdown, expanded) {
      if (!button || !dropdown) return;
      dropdown.classList.toggle("hidden", !expanded);
      button.setAttribute("aria-expanded", expanded ? "true" : "false");
    }

    function setMobileMenu(expanded) {
      if (!navToggle || !mobileMenu) return;
      setExpanded(navToggle, mobileMenu, expanded);
      openIcon?.classList.toggle("hidden", expanded);
      closeIcon?.classList.toggle("hidden", !expanded);
      navToggle.setAttribute(
        "aria-label",
        expanded ? "Cerrar menú de navegación" : "Abrir menú de navegación",
      );
    }

    header.addEventListener("click", function (event) {
      if (event.target.closest("#profile-menu-btn")) {
        event.stopPropagation();
        const expanded = profileDropdown?.classList.contains("hidden") ?? false;
        setExpanded(profileButton, profileDropdown, expanded);
        setExpanded(notificationButton, notificationDropdown, false);
        setMobileMenu(false);
        return;
      }
      if (event.target.closest("#notif-menu-btn")) {
        event.stopPropagation();
        const expanded = notificationDropdown?.classList.contains("hidden") ?? false;
        setExpanded(notificationButton, notificationDropdown, expanded);
        setExpanded(profileButton, profileDropdown, false);
        setMobileMenu(false);
        return;
      }
      if (event.target.closest("#nav-toggle")) {
        setMobileMenu(mobileMenu?.classList.contains("hidden") ?? false);
        setExpanded(profileButton, profileDropdown, false);
        setExpanded(notificationButton, notificationDropdown, false);
        return;
      }
      if (event.target.closest("#mobile-menu a")) setMobileMenu(false);
    });

    document.addEventListener("click", function (event) {
      if (!header.contains(event.target)) setMobileMenu(false);
      if (profileMenu && !profileMenu.contains(event.target)) {
        setExpanded(profileButton, profileDropdown, false);
      }
      if (notificationMenu && !notificationMenu.contains(event.target)) {
        setExpanded(notificationButton, notificationDropdown, false);
      }
    });

    window.matchMedia("(min-width: 64rem)").addEventListener("change", () => setMobileMenu(false));

    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      const profileWasOpen = profileButton?.getAttribute("aria-expanded") === "true";
      const notificationsWereOpen =
        notificationButton?.getAttribute("aria-expanded") === "true";
      const mobileWasOpen = navToggle?.getAttribute("aria-expanded") === "true";
      setExpanded(profileButton, profileDropdown, false);
      setExpanded(notificationButton, notificationDropdown, false);
      setMobileMenu(false);
      if (profileWasOpen) profileButton?.focus();
      else if (notificationsWereOpen) notificationButton?.focus();
      else if (mobileWasOpen) navToggle?.focus();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeNavbar, { once: true });
  } else {
    initializeNavbar();
  }
})();

window.addEventListener("pageshow", async () => {
  const menu = document.querySelector("[data-count-url]");
  if (!menu) return;
  try {
    const response = await fetch(menu.dataset.countUrl, {
      cache: "no-store",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return;
    const { unread_count: count } = await response.json();
    const badge = menu.querySelector("[data-notification-count]");
    if (badge && Number.isInteger(count)) {
      badge.textContent = count;
      badge.hidden = count === 0;
      document
        .querySelectorAll("[data-unread-text]")
        .forEach((el) => (el.textContent = count));
    }
  } catch (_) {
    /* Mantener el último estado conocido cuando no hay conexión. */
  }
});

document.addEventListener("submit", async (event) => {
  const form = event.target.closest("[data-notification-read]");
  if (!form) return;
  event.preventDefault();
  const button = form.querySelector("button");
  if (button.disabled) return;
  button.disabled = true;
  try {
    const response = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    if (!response.ok) throw new Error("No se pudo marcar la notificación.");
    const result = await response.json();
    if (!result.success) throw new Error("La notificación ya no está disponible.");
    const id = form.closest("[data-notification-id]").dataset.notificationId;
    document
      .querySelectorAll(
        `[data-notification-id="${id}"] [data-notification-read] button`,
      )
      .forEach((el) => {
        el.textContent = "Leída";
        el.disabled = true;
        el.closest("[data-notification-id]").removeAttribute("data-notification-unread");
      });
    document.querySelectorAll("[data-notification-count]").forEach((el) => {
      el.textContent = result.unread_count;
      el.hidden = result.unread_count === 0;
    });
    document
      .querySelectorAll("[data-unread-text]")
      .forEach((el) => (el.textContent = result.unread_count));
  } catch (error) {
    button.disabled = false;
    window.AlertQueue?.enqueue({ type: "error", message: error.message });
  }
});
