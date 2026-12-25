const mobileMenu = document.getElementById("mobile-menu");
const mobileMenuToggle = document.querySelector("[data-mobile-menu-toggle]");

if (mobileMenu && mobileMenuToggle) {
  function setMobileMenu(open) {
    mobileMenu.hidden = !open;
    mobileMenuToggle.setAttribute("aria-expanded", String(open));
  }

  mobileMenuToggle.addEventListener("click", () => setMobileMenu(mobileMenu.hidden));

  mobileMenu.addEventListener("click", (event) => {
    const link = event.target.closest("a");
    if (!link) return;
    setMobileMenu(false);

    if (link.hash) {
      const section = document.getElementById(link.hash.slice(1));
      if (section) {
        section.tabIndex = -1;
        section.focus({ preventScroll: true });
      }
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !mobileMenu.hidden) {
      setMobileMenu(false);
      mobileMenuToggle.focus();
    }
  });

  window.matchMedia("(min-width: 64rem)").addEventListener("change", () => setMobileMenu(false));
}
