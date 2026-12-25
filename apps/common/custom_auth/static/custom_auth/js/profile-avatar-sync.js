(() => {
  "use strict";

  function updateAvatar(url) {
    document.querySelectorAll("[data-profile-avatar-image]").forEach((image) => {
      if (url) {
        image.src = url;
        image.hidden = false;
      } else {
        image.removeAttribute("src");
        image.hidden = true;
      }
    });

    document
      .querySelectorAll("[data-profile-avatar-fallback]")
      .forEach((fallback) => {
        fallback.hidden = Boolean(url);
      });
  }

  document.addEventListener("image-upload:preview", (event) => {
    updateAvatar(event.detail.url);
  });

  document.addEventListener("image-upload:reset", (event) => {
    updateAvatar(event.detail.url);
  });
})();
